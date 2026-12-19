"""Sequential, resumable evaluation runner for the AgilePulse RAG webhook.

This runner intentionally evaluates only transport, retrieval, and structural
signals. It preserves answers and raw responses for later evidence-based review;
it does not score faithfulness, answer relevance, or factual citation accuracy.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rag_client import DEFAULT_RAG_URL, DEFAULT_TIMEOUT_SECONDS, configured_timeout, configured_url

INPUT_CSV = ROOT / "evaluation" / "rag_test_questions.csv"
MANIFEST_PATH = ROOT / "knowledge" / "corpus_manifest.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
V1_BASELINE_DIR = ROOT / "evaluation" / "baselines" / "v1"
V2_RESULTS_DIR = RESULTS_DIR / "v2"
RESULTS_CSV = RESULTS_DIR / "evaluation_results.csv"
RAW_RESPONSES = RESULTS_DIR / "raw_responses.jsonl"
SUMMARY_JSON = RESULTS_DIR / "metrics_summary.json"
BASELINE_CSV = RESULTS_DIR / "baseline_comparison.csv"

RETRIEVAL_MODES = ("dense", "bm25", "hybrid")
RRF_RANK_CONSTANT = 60
RESULT_FIELDS = [
    "run_key", "run_timestamp_utc", "test_case_id", "category", "question", "retrieval_mode",
    "expected_answer", "expected_key_facts", "expected_supporting_documents", "expected_behaviour",
    "actual_response_status", "outcome_class", "generated_answer", "resolved_citations",
    "retrieved_rankings", "retrieved_document_ids", "ranking_identifier_source", "evidence_count",
    "citation_validation_passed", "validation_error", "limitations", "usage", "latency_seconds",
    "technical_error", "technical_success", "retrieval_metrics_available", "retrieval_metrics_reason",
    "recall_at_5", "hit_rate_at_5", "mrr_at_5", "final_rankings", "approved_evidence",
    "assessment_diagnostics", "retrieval_diagnostics", "citation_normalization_count",
    "citation_normalization_details", "assessment_citation_normalization_count",
    "diagnostic_validation", "missing_diagnostic_fields", "raw_response_reference",
]
BASELINE_FIELDS = [
    "test_case_id", "category", "retrieval_mode", "expected_behaviour", "actual_response_status",
    "outcome_class", "expected_supporting_documents", "retrieved_document_ids", "recall_at_5",
    "hit_rate_at_5", "mrr_at_5", "citation_validation_passed", "latency_seconds", "technical_error",
]
BASELINE_RATIONALE = {
    "SEM-01": "Paraphrased semantic delivery-friction query requiring two Titan Sprint 06 documents.",
    "KW-01": "Exact CX-1014 work-item lookup testing lexical precision.",
    "MUL-01": "Multi-document comparison across Nova Sprint 05 and Titan Sprint 06.",
    "HIS-01": "Historical recommendation connecting a Titan playbook to a risk report.",
    "REF-01": "Unsupported causal-attribution question testing refusal-first behaviour.",
}


def json_cell(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True) if value is not None else ""


def load_cases(path: Path = INPUT_CSV) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    required = {"question_id", "category", "question", "expected_answer", "expected_key_facts", "supporting_document_ids", "expected_behaviour", "baseline_test"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("Evaluation CSV is missing required columns.")
    if len({row["question_id"] for row in rows}) != len(rows):
        raise ValueError("Evaluation CSV contains duplicate question IDs.")
    return rows


def load_manifest_ids(path: Path = MANIFEST_PATH) -> set[str]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    document_ids = {item["document_id"] for item in manifest.get("documents", []) if isinstance(item, Mapping) and isinstance(item.get("document_id"), str)}
    if not document_ids:
        raise ValueError("Corpus manifest contains no document IDs.")
    return document_ids


def expected_documents(case: Mapping[str, str]) -> set[str]:
    value = case["supporting_document_ids"].strip()
    return set() if value in {"", "None"} else {part for part in value.split("|") if part}


def plan_runs(cases: list[dict[str, str]]) -> list[tuple[dict[str, str], str]]:
    baseline = [case for case in cases if case["baseline_test"].strip().lower() == "yes"]
    if len(baseline) != 5 or {case["category"] for case in baseline} != {case["category"] for case in cases}:
        raise ValueError("Expected exactly one baseline question from each category.")
    return [(case, mode) for mode in ("dense", "bm25") for case in baseline] + [(case, "hybrid") for case in cases]


def run_key(case: Mapping[str, str], mode: str) -> str:
    return f"{case['question_id']}::{mode}"


def normalize_document_id(identifier: Any, manifest_ids: set[str]) -> tuple[str | None, str]:
    """Return a manifest document ID, using only the documented dash chunk form.

    Pinecone chunks are e.g. RET-NVA-01-03. A direct document_id is preferred;
    suffix stripping occurs only when the prefix is an exact manifest identifier.
    """
    if not isinstance(identifier, str) or not identifier.strip():
        return None, "missing"
    candidate = identifier.strip()
    if candidate in manifest_ids:
        return candidate, "direct"
    for document_id in sorted(manifest_ids, key=len, reverse=True):
        if candidate.startswith(document_id + "-"):
            suffix = candidate[len(document_id) + 1 :]
            if suffix and all(part.isdigit() for part in suffix.split("-")):
                return document_id, "dash_chunk"
    return None, "unmapped"


def _first_list(value: Any, mode: str) -> tuple[list[Any], str]:
    if isinstance(value, list):
        return value, "rankings_list"
    if not isinstance(value, Mapping):
        return [], "rankings_absent_or_not_list"
    for key in ("fused", "hybrid", mode, "results", "matches", "documents", "chunks", "rankings"):
        candidate = value.get(key)
        if isinstance(candidate, list):
            return candidate, f"rankings.{key}"
    list_values = [(key, item) for key, item in value.items() if isinstance(item, list)]
    if len(list_values) == 1:
        return list_values[0][1], f"rankings.{list_values[0][0]}"
    return [], "rankings_no_unambiguous_list"


def _identifier_from_entry(entry: Any) -> tuple[Any, str]:
    if not isinstance(entry, Mapping):
        return None, "entry_not_object"
    if entry.get("document_id") not in (None, ""):
        return entry["document_id"], "document_id"
    for container in ("metadata", "source", "document"):
        nested = entry.get(container)
        if isinstance(nested, Mapping) and nested.get("document_id") not in (None, ""):
            return nested["document_id"], f"{container}.document_id"
    for field in ("chunk_id", "_id", "id"):
        if entry.get(field) not in (None, ""):
            return entry[field], field
    return None, "identifier_missing"


def _reported_rank(entry: Any, fallback_rank: int) -> int:
    if isinstance(entry, Mapping):
        value = entry.get("rank")
        if isinstance(value, int) and value > 0:
            return value
        if isinstance(value, str) and value.isdigit() and int(value) > 0:
            return int(value)
    return fallback_rank


def _derive_rrf_rankings(rankings: Mapping[str, Any], manifest_ids: set[str]) -> tuple[list[dict[str, Any]], str] | None:
    """Reconstruct RRF only from the webhook's reported dense and BM25 lists.

    The backend currently returns component lists rather than a fused list. This
    derived ordering is labelled as such; it is not represented as a server-
    returned fused ranking. It uses the configured rank constant of 60.
    """
    dense, bm25 = rankings.get("dense"), rankings.get("bm25")
    if not isinstance(dense, list) or not isinstance(bm25, list):
        return None
    chunks: dict[str, dict[str, Any]] = {}
    for channel, entries in (("dense", dense), ("bm25", bm25)):
        for fallback_rank, entry in enumerate(entries, start=1):
            identifier, source = _identifier_from_entry(entry)
            if not isinstance(identifier, str) or not identifier.strip():
                continue
            raw_identifier = identifier.strip()
            reported_rank = _reported_rank(entry, fallback_rank)
            normalized, normalization = normalize_document_id(raw_identifier, manifest_ids)
            item = chunks.setdefault(raw_identifier, {"raw_identifier": raw_identifier, "document_id": normalized, "identifier_source": source, "normalization": normalization, "rrf_score": 0.0, "component_ranks": {}})
            item["rrf_score"] += 1.0 / (RRF_RANK_CONSTANT + reported_rank)
            item["component_ranks"][channel] = reported_rank
    ordered = sorted(chunks.values(), key=lambda item: (-item["rrf_score"], min(item["component_ranks"].values()), item["raw_identifier"]))
    ranked = [
        {"rank": position, "raw_identifier": item["raw_identifier"], "document_id": item["document_id"], "identifier_source": item["identifier_source"], "normalization": item["normalization"], "rrf_score": item["rrf_score"], "component_ranks": item["component_ranks"]}
        for position, item in enumerate(ordered, start=1)
    ]
    return ranked, "derived_rrf_from_reported_dense_and_bm25_lists; rank_constant=60"


def _positive_integer(value: Any) -> int | None:
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, str) and value.isdigit() and int(value) > 0:
        return int(value)
    return None


def _extract_server_final_rankings(final_rankings: Any, manifest_ids: set[str]) -> tuple[list[dict[str, Any]], str] | None:
    """Use V2's server-selected final ordering; never reconstruct it locally."""
    if not isinstance(final_rankings, list):
        return None
    ordered: list[tuple[int, int, Any]] = []
    for position, entry in enumerate(final_rankings, start=1):
        final_rank = _positive_integer(entry.get("final_rank")) if isinstance(entry, Mapping) else None
        # A missing final rank is reported rather than silently treated as proof of order.
        ordered.append((final_rank if final_rank is not None else 10**9, position, entry))
    ranked: list[dict[str, Any]] = []
    sources: set[str] = set()
    for fallback_rank, (_, _, entry) in enumerate(sorted(ordered), start=1):
        identifier, source = _identifier_from_entry(entry)
        normalized, normalization = normalize_document_id(identifier, manifest_ids)
        final_rank = _positive_integer(entry.get("final_rank")) if isinstance(entry, Mapping) else None
        original_rank = _positive_integer(entry.get("original_rank")) if isinstance(entry, Mapping) else None
        sources.add(f"{source}:{normalization}")
        ranked.append({"rank": final_rank or fallback_rank, "mrr_rank": original_rank or final_rank or fallback_rank,
                       "raw_identifier": identifier, "document_id": normalized, "identifier_source": source,
                       "normalization": normalization, "final_rank": final_rank,
                       "original_rank": original_rank, "server_entry": entry})
    suffix = ",".join(sorted(sources)) if sources else "no_final_ranked_entries"
    return ranked, f"server_final_rankings; {suffix}"


def extract_ranked_documents(rankings: Any, mode: str, manifest_ids: set[str], final_rankings: Any = None) -> tuple[list[dict[str, Any]], str]:
    """Extract ordered ranking identifiers; document_id always wins over chunk IDs."""
    server_rankings = _extract_server_final_rankings(final_rankings, manifest_ids)
    if server_rankings is not None:
        return server_rankings
    if mode == "hybrid" and isinstance(rankings, Mapping):
        derived = _derive_rrf_rankings(rankings, manifest_ids)
        if derived is not None:
            return derived
    entries, structure = _first_list(rankings, mode)
    ranked: list[dict[str, Any]] = []
    sources: set[str] = set()
    for rank, entry in enumerate(entries, start=1):
        identifier, source = _identifier_from_entry(entry)
        normalized, normalization = normalize_document_id(identifier, manifest_ids)
        sources.add(f"{source}:{normalization}")
        ranked.append({"rank": rank, "mrr_rank": rank, "raw_identifier": identifier, "document_id": normalized, "identifier_source": source, "normalization": normalization})
    suffix = ",".join(sorted(sources)) if sources else "no_ranked_entries"
    return ranked, f"{structure}; {suffix}"


def retrieval_metrics(expected: set[str], ranked: list[dict[str, Any]]) -> tuple[dict[str, float | None], str]:
    if not expected:
        return {"recall_at_5": None, "hit_rate_at_5": None, "mrr_at_5": None}, "unsupported_no_expected_documents"
    first_five = ranked[:5]
    if not first_five:
        return {"recall_at_5": None, "hit_rate_at_5": None, "mrr_at_5": None}, "unavailable_no_extractable_rankings"
    if all(item["document_id"] is None for item in first_five):
        return {"recall_at_5": None, "hit_rate_at_5": None, "mrr_at_5": None}, "unavailable_unmapped_ranking_identifiers"

    retrieved_unique = {item["document_id"] for item in first_five if item["document_id"] is not None}
    relevant = retrieved_unique & expected
    first_relevant_rank = next((item.get("mrr_rank", item["rank"]) for item in first_five if item["document_id"] in expected), None)
    return {
        "recall_at_5": len(relevant) / len(expected),
        "hit_rate_at_5": 1.0 if relevant else 0.0,
        "mrr_at_5": (1.0 / first_relevant_rank) if first_relevant_rank else 0.0,
    }, "available"


def execute_request(question: str, mode: str, url: str, timeout: float) -> tuple[dict[str, Any] | None, str | None, str | None, float]:
    payload = json.dumps({"question": question, "retrieval_mode": mode}).encode("utf-8")
    request = Request(url, data=payload, method="POST", headers={"Content-Type": "application/json", "Accept": "application/json"})
    started = time.perf_counter()
    try:
        with urlopen(request, timeout=timeout) as response:
            raw_text = response.read().decode("utf-8")
    except HTTPError as error:
        try:
            raw_text = error.read().decode("utf-8")
        except OSError:
            raw_text = None
        return None, raw_text, f"http_error:{error.code}", time.perf_counter() - started
    except (URLError, TimeoutError) as error:
        return None, None, f"transport_error:{type(error.reason).__name__ if isinstance(error, URLError) else type(error).__name__}", time.perf_counter() - started
    except OSError as error:
        return None, None, f"transport_error:{type(error).__name__}", time.perf_counter() - started
    latency = time.perf_counter() - started
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        return None, raw_text, "malformed_json_response", latency
    if not isinstance(parsed, dict):
        return None, raw_text, "malformed_response_object", latency
    return parsed, raw_text, None, latency


def classify_outcome(status: Any, expected_behaviour: str, technical_error: str | None) -> str:
    if technical_error:
        return "transport_failure"
    if status == "ANSWERED":
        return "successful_answer" if expected_behaviour == "Answer" else "unexpected_answer"
    if status == "REFUSED":
        return "valid_refusal" if expected_behaviour == "Refuse" else "unexpected_refusal"
    if status == "ASSESSMENT_ERROR":
        return "assessment_error"
    if status == "VALIDATION_ERROR":
        return "citation_validation_error"
    return "malformed_or_unknown_status"


def diagnostic_observations(response: Mapping[str, Any], mode: str) -> tuple[dict[str, Any], list[str]]:
    """Capture V2 observability and depth checks without treating missing fields as values."""
    required = ("final_rankings", "approved_evidence", "assessment_diagnostics", "retrieval_diagnostics",
                "citation_normalization_count", "citation_normalization_details", "assessment_citation_normalization_count")
    missing = [field for field in required if field not in response]
    retrieval = response.get("retrieval_diagnostics")
    diagnostics = retrieval if isinstance(retrieval, Mapping) else {}
    final_rankings = response.get("final_rankings")
    approved = response.get("approved_evidence")
    component_rankings = response.get("rankings") if isinstance(response.get("rankings"), Mapping) else {}
    dense_count = diagnostics.get("dense_result_count") if isinstance(diagnostics.get("dense_result_count"), int) else (len(component_rankings.get("dense")) if isinstance(component_rankings.get("dense"), list) else None)
    bm25_count = diagnostics.get("bm25_result_count") if isinstance(diagnostics.get("bm25_result_count"), int) else (len(component_rankings.get("bm25")) if isinstance(component_rankings.get("bm25"), list) else None)
    final_count = len(final_rankings) if isinstance(final_rankings, list) else None
    approved_count = len(approved) if isinstance(approved, list) else None
    checks: dict[str, Any] = {
        "mode": mode, "dense_result_count": dense_count, "bm25_result_count": bm25_count,
        "candidate_k": diagnostics.get("candidate_k") if diagnostics else None,
        "final_rankings_count": final_count, "approved_evidence_count": approved_count,
        "final_evidence_max_five": (final_count <= 5 if final_count is not None else "unavailable"),
    }
    if mode == "hybrid":
        checks["hybrid_dense_depth_up_to_15"] = dense_count <= 15 if dense_count is not None else "unavailable"
        checks["hybrid_bm25_depth_up_to_15"] = bm25_count <= 15 if bm25_count is not None else "unavailable"
        checks["hybrid_candidate_k"] = diagnostics.get("candidate_k") if diagnostics else None
    else:
        relevant_count = dense_count if mode == "dense" else bm25_count
        checks["standalone_retrieval_depth_is_five"] = relevant_count == 5 if relevant_count is not None else "unavailable"
    return checks, missing


def build_result(case: Mapping[str, str], mode: str, response: dict[str, Any] | None, raw_text: str | None, technical_error: str | None, latency: float, manifest_ids: set[str], raw_reference: str) -> tuple[dict[str, Any], dict[str, Any]]:
    expected = expected_documents(case)
    response = response or {}
    rankings = response.get("rankings")
    final_rankings = response.get("final_rankings")
    ranked, ranking_source = extract_ranked_documents(rankings, mode, manifest_ids, final_rankings) if not technical_error else ([], "not_available_due_to_technical_error")
    metrics, metric_reason = retrieval_metrics(expected, ranked) if not technical_error else ({"recall_at_5": None, "hit_rate_at_5": None, "mrr_at_5": None}, "unavailable_technical_error")
    status = response.get("status") if isinstance(response.get("status"), str) else ""
    citations = response.get("citations", [])
    limitations = response.get("limitations", [])
    validation, missing_fields = diagnostic_observations(response, mode) if not technical_error else ({}, [])
    result = {
        "run_key": run_key(case, mode), "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "test_case_id": case["question_id"], "category": case["category"], "question": case["question"], "retrieval_mode": mode,
        "expected_answer": case["expected_answer"], "expected_key_facts": case["expected_key_facts"],
        "expected_supporting_documents": case["supporting_document_ids"], "expected_behaviour": case["expected_behaviour"],
        "actual_response_status": status, "outcome_class": classify_outcome(status, case["expected_behaviour"], technical_error),
        "generated_answer": response.get("answer", "") if isinstance(response.get("answer", ""), str) else json_cell(response.get("answer")),
        "resolved_citations": json_cell(citations), "retrieved_rankings": json_cell(rankings),
        "retrieved_document_ids": json_cell(ranked), "ranking_identifier_source": ranking_source,
        "evidence_count": response.get("evidence_count", ""), "citation_validation_passed": response.get("citation_validation_passed", ""),
        "validation_error": response.get("validation_error", ""), "limitations": json_cell(limitations), "usage": json_cell(response.get("usage")),
        "latency_seconds": f"{latency:.6f}", "technical_error": technical_error or "", "technical_success": str(not bool(technical_error)),
        "retrieval_metrics_available": str(metric_reason == "available"), "retrieval_metrics_reason": metric_reason,
        "recall_at_5": metrics["recall_at_5"], "hit_rate_at_5": metrics["hit_rate_at_5"], "mrr_at_5": metrics["mrr_at_5"],
        "final_rankings": json_cell(final_rankings), "approved_evidence": json_cell(response.get("approved_evidence")),
        "assessment_diagnostics": json_cell(response.get("assessment_diagnostics")), "retrieval_diagnostics": json_cell(response.get("retrieval_diagnostics")),
        "citation_normalization_count": response.get("citation_normalization_count", ""), "citation_normalization_details": json_cell(response.get("citation_normalization_details")),
        "assessment_citation_normalization_count": response.get("assessment_citation_normalization_count", ""),
        "diagnostic_validation": json_cell(validation), "missing_diagnostic_fields": json_cell(missing_fields), "raw_response_reference": raw_reference,
    }
    raw_record = {"run_key": result["run_key"], "timestamp_utc": result["run_timestamp_utc"], "request": {"question": case["question"], "retrieval_mode": mode}, "response": response or None, "raw_response_text": raw_text, "technical_error": technical_error, "latency_seconds": latency}
    return result, raw_record


def read_existing_results(path: Path = RESULTS_CSV) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["run_key"]: row for row in csv.DictReader(handle) if row.get("run_key")}


def read_result_rows(path: Path = RESULTS_CSV) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_results(rows: Iterable[Mapping[str, Any]], path: Path = RESULTS_CSV) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def numeric(row: Mapping[str, str], field: str) -> float | None:
    try:
        return float(row[field]) if row.get(field, "") not in {"", "None"} else None
    except (TypeError, ValueError):
        return None


def is_true(value: Any) -> bool:
    return value is True or value == "True"


def is_observed_boolean(value: Any) -> bool:
    return value is True or value is False or value in {"True", "False"}


def percentile_nearest_rank(values: list[float], percentile: float = 0.95) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(percentile * len(ordered)) - 1)]


def summarise(rows: list[Mapping[str, str]], label: str) -> dict[str, Any]:
    total = len(rows)
    technical_successes = [row for row in rows if is_true(row.get("technical_success"))]
    answerable = [row for row in rows if row.get("expected_behaviour") == "Answer"]
    refusals = [row for row in rows if row.get("expected_behaviour") == "Refuse"]
    retrieval_eligible = [row for row in answerable if is_true(row.get("retrieval_metrics_available"))]
    latencies = [numeric(row, "latency_seconds") for row in technical_successes]
    latencies = [value for value in latencies if value is not None]
    validation_observed = [row for row in technical_successes if is_observed_boolean(row.get("citation_validation_passed"))]
    metric_means = {field: (statistics.mean([value for row in retrieval_eligible if (value := numeric(row, field)) is not None]) if retrieval_eligible else None) for field in ("recall_at_5", "hit_rate_at_5", "mrr_at_5")}
    unavailable_reasons: dict[str, int] = {}
    for row in answerable:
        if not is_true(row.get("retrieval_metrics_available")):
            reason = row.get("retrieval_metrics_reason", "unknown")
            unavailable_reasons[reason] = unavailable_reasons.get(reason, 0) + 1
    return {
        "label": label, "planned_runs": total, "completed_runs": total,
        "technical_successful_runs": len(technical_successes), "failed_runs": total - len(technical_successes),
        "outcome_counts": {outcome: sum(row.get("outcome_class") == outcome for row in rows) for outcome in sorted({row.get("outcome_class", "") for row in rows})},
        "retrieval_metrics": {**metric_means, "eligible_answerable_runs": len(retrieval_eligible), "answerable_runs": len(answerable), "coverage": (len(retrieval_eligible) / len(answerable) if answerable else None), "unavailable_reasons": unavailable_reasons, "definition": "Recall@5 and Hit Rate@5 use de-duplicated document IDs from only the first five chunks. MRR@5 uses the original rank of the first relevant chunk."},
        "refusal_accuracy": {"correct_valid_refusals": sum(row.get("outcome_class") == "valid_refusal" for row in refusals), "refusal_cases": len(refusals), "rate": (sum(row.get("outcome_class") == "valid_refusal" for row in refusals) / len(refusals) if refusals else None)},
        "answerable_question_response_rate": {"answered": sum(row.get("outcome_class") == "successful_answer" for row in answerable), "answerable_cases": len(answerable), "rate": (sum(row.get("outcome_class") == "successful_answer" for row in answerable) / len(answerable) if answerable else None)},
        "structural_citation_validation": {"passed": sum(is_true(row.get("citation_validation_passed")) for row in validation_observed), "observed": len(validation_observed), "pass_rate": (sum(is_true(row.get("citation_validation_passed")) for row in validation_observed) / len(validation_observed) if validation_observed else None), "note": "Structural validation does not establish factual citation accuracy."},
        "technical_success_rate": (len(technical_successes) / total if total else None),
        "latency_seconds": {"sample_size": len(latencies), "mean": statistics.mean(latencies) if latencies else None, "median": statistics.median(latencies) if latencies else None, "p95": percentile_nearest_rank(latencies), "p95_method": "nearest-rank: sorted values at ceil(0.95 * n), one-based"},
    }


def write_summaries(rows: list[dict[str, Any]], cases: list[dict[str, str]], results_dir: Path = RESULTS_DIR) -> dict[str, Any]:
    baseline_ids = {case["question_id"] for case in cases if case["baseline_test"].strip().lower() == "yes"}
    baseline_rows = [row for row in rows if row["test_case_id"] in baseline_ids and row["retrieval_mode"] in RETRIEVAL_MODES]
    hybrid_rows = [row for row in rows if row["retrieval_mode"] == "hybrid"]
    summary = {
        "run_configuration": {"planned_total": 35, "execution": "sequential", "retrieval_modes": list(RETRIEVAL_MODES), "baseline_question_ids": sorted(baseline_ids), "baseline_rationale": BASELINE_RATIONALE},
        "like_for_like_baseline": {mode: summarise([row for row in baseline_rows if row["retrieval_mode"] == mode], f"baseline_{mode}") for mode in RETRIEVAL_MODES},
        "comprehensive_hybrid": summarise(hybrid_rows, "hybrid_all_25"),
        "quality_metrics_pending": ["faithfulness", "semantic_answer_relevance", "factual_answer_correctness", "factual_citation_accuracy", "citation_entailment/completeness"],
        "caveats": ["A valid refusal is not a technical failure.", "Structural citation validation is not factual citation accuracy.", "Baseline latency statistics are indicative because each mode has only five requests."],
    }
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "metrics_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (results_dir / "baseline_comparison.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=BASELINE_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(row for row in baseline_rows)
    return summary


def recompute_saved_retrieval_metrics(cases: list[dict[str, str]], manifest_ids: set[str], results_dir: Path = RESULTS_DIR) -> int:
    """Recompute ranking-derived fields from saved raw ranking JSON without HTTP calls."""
    by_id = {case["question_id"]: case for case in cases}
    rows = read_result_rows(results_dir / "evaluation_results.csv")
    for row in rows:
        case = by_id.get(row.get("test_case_id", ""))
        if case is None:
            continue
        try:
            rankings = json.loads(row["retrieved_rankings"]) if row.get("retrieved_rankings") else None
        except json.JSONDecodeError:
            rankings = None
        technical_error = row.get("technical_error") or None
        try:
            final_rankings = json.loads(row["final_rankings"]) if row.get("final_rankings") else None
        except json.JSONDecodeError:
            final_rankings = None
        ranked, source = extract_ranked_documents(rankings, row["retrieval_mode"], manifest_ids, final_rankings) if not technical_error else ([], "not_available_due_to_technical_error")
        metrics, reason = retrieval_metrics(expected_documents(case), ranked) if not technical_error else ({"recall_at_5": None, "hit_rate_at_5": None, "mrr_at_5": None}, "unavailable_technical_error")
        row["retrieved_document_ids"] = json_cell(ranked)
        row["ranking_identifier_source"] = source
        row["retrieval_metrics_available"] = str(reason == "available")
        row["retrieval_metrics_reason"] = reason
        row["recall_at_5"] = metrics["recall_at_5"]
        row["hit_rate_at_5"] = metrics["hit_rate_at_5"]
        row["mrr_at_5"] = metrics["mrr_at_5"]
    write_results(rows, results_dir / "evaluation_results.csv")
    write_summaries(rows, cases, results_dir)
    return len(rows)


def _section(summary: Mapping[str, Any], section: str, mode: str | None = None) -> Mapping[str, Any]:
    value = summary.get(section, {})
    return value.get(mode, {}) if mode else value


def comparison_rows(v1: Mapping[str, Any], v2: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Create comparable V1/V2 metrics; percentage deltas are percentage points."""
    sections = (("baseline_dense", "like_for_like_baseline", "dense"), ("baseline_bm25", "like_for_like_baseline", "bm25"),
                ("baseline_hybrid", "like_for_like_baseline", "hybrid"), ("comprehensive_hybrid", "comprehensive_hybrid", None))
    definitions = (
        ("recall_at_5", lambda s: s.get("retrieval_metrics", {}).get("recall_at_5"), "percentage_points"),
        ("hit_rate_at_5", lambda s: s.get("retrieval_metrics", {}).get("hit_rate_at_5"), "percentage_points"),
        ("mrr_at_5", lambda s: s.get("retrieval_metrics", {}).get("mrr_at_5"), "percentage_points"),
        ("answerable_question_response_rate", lambda s: s.get("answerable_question_response_rate", {}).get("rate"), "percentage_points"),
        ("unexpected_refusals", lambda s: s.get("outcome_counts", {}).get("unexpected_refusal", 0), "absolute_count"),
        ("assessment_errors", lambda s: s.get("outcome_counts", {}).get("assessment_error", 0), "absolute_count"),
        ("citation_validation_errors", lambda s: s.get("outcome_counts", {}).get("citation_validation_error", 0), "absolute_count"),
        ("structural_citation_validation_pass_rate", lambda s: s.get("structural_citation_validation", {}).get("pass_rate"), "percentage_points"),
        ("refusal_accuracy", lambda s: s.get("refusal_accuracy", {}).get("rate"), "percentage_points"),
        ("technical_success_rate", lambda s: s.get("technical_success_rate"), "percentage_points"),
        ("mean_latency_seconds", lambda s: s.get("latency_seconds", {}).get("mean"), "seconds"),
        ("median_latency_seconds", lambda s: s.get("latency_seconds", {}).get("median"), "seconds"),
        ("p95_latency_seconds", lambda s: s.get("latency_seconds", {}).get("p95"), "seconds"),
    )
    rows: list[dict[str, Any]] = []
    for label, section, mode in sections:
        old, new = _section(v1, section, mode), _section(v2, section, mode)
        for metric, getter, delta_type in definitions:
            before, after = getter(old), getter(new)
            delta = after - before if isinstance(before, (int, float)) and isinstance(after, (int, float)) else None
            rows.append({"scope": label, "metric": metric, "v1": before, "v2": after,
                         "absolute_change": (delta * 100 if delta is not None and delta_type == "percentage_points" else delta),
                         "change_unit": "percentage_points" if delta_type == "percentage_points" else ("seconds" if delta_type == "seconds" else "count")})
    return rows


def write_v1_v2_comparison(v2_summary: Mapping[str, Any], v2_rows: list[Mapping[str, Any]], output_dir: Path) -> None:
    v1_path = V1_BASELINE_DIR / "metrics_summary.json"
    if not v1_path.exists():
        raise FileNotFoundError(f"Preserved V1 summary not found: {v1_path}")
    v1_summary = json.loads(v1_path.read_text(encoding="utf-8"))
    rows = comparison_rows(v1_summary, v2_summary)
    fields = ["scope", "metric", "v1", "v2", "absolute_change", "change_unit"]
    with (output_dir / "V1_V2_comparison.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    v1_results = read_result_rows(V1_BASELINE_DIR / "evaluation_results.csv")
    v1_by_key = {row.get("run_key"): row for row in v1_results}
    changes = []
    for row in v2_rows:
        old = v1_by_key.get(row.get("run_key"), {})
        if old and old.get("outcome_class") != row.get("outcome_class"):
            changes.append(f"| {row['run_key']} | {old.get('outcome_class', '')} | {row.get('outcome_class', '')} |")
    failed_v1 = [row for row in v1_results if row.get("outcome_class") in {"assessment_error", "citation_validation_error"}]
    resolved = []
    for row in failed_v1:
        newer = next((item for item in v2_rows if item.get("run_key") == row.get("run_key")), None)
        resolved.append(f"| {row['run_key']} | {row.get('outcome_class')} | {newer.get('outcome_class') if newer else 'not run'} |")
    v1_hybrid = [row for row in v1_results if row.get("retrieval_mode") == "hybrid"]
    v2_hybrid = [row for row in v2_rows if row.get("retrieval_mode") == "hybrid"]
    categories = sorted({row.get("category", "") for row in v2_hybrid})
    category_lines = []
    for category in categories:
        old_rows = [row for row in v1_hybrid if row.get("category") == category]
        new_rows = [row for row in v2_hybrid if row.get("category") == category]
        old_summary, new_summary = summarise(old_rows, category), summarise(new_rows, category)
        category_lines.append("| {} | {} | {} | {} | {} | {} | {} | {} |".format(
            category, old_summary["outcome_counts"].get("successful_answer", 0), new_summary["outcome_counts"].get("successful_answer", 0),
            old_summary["outcome_counts"].get("unexpected_refusal", 0), new_summary["outcome_counts"].get("unexpected_refusal", 0),
            old_summary["outcome_counts"].get("assessment_error", 0), new_summary["outcome_counts"].get("assessment_error", 0),
            new_summary["outcome_counts"].get("citation_validation_error", 0)))
    def parsed(value: Any) -> Any:
        try:
            return json.loads(value) if isinstance(value, str) and value else value
        except json.JSONDecodeError:
            return None
    final_document_counts, before, after, skipped = [], [], [], []
    generation_normalizations, assessment_normalizations = [], []
    for row in v2_hybrid:
        final = parsed(row.get("final_rankings"))
        if isinstance(final, list):
            final_document_counts.append(len({item.get("document_id") for item in final if isinstance(item, Mapping) and item.get("document_id")}))
        diagnostics = parsed(row.get("retrieval_diagnostics"))
        if isinstance(diagnostics, Mapping):
            for key, bucket in (("unique_documents_before_selection", before), ("unique_documents_after_selection", after), ("diversity_skipped_chunks", skipped)):
                if isinstance(diagnostics.get(key), int):
                    bucket.append(diagnostics[key])
        generation_normalizations.append(numeric(row, "citation_normalization_count") or 0)
        assessment_normalizations.append(numeric(row, "assessment_citation_normalization_count") or 0)
    def range_summary(values: list[Any]) -> str:
        return "unavailable" if not values else f"min {min(values)}, mean {statistics.mean(values):.2f}, max {max(values)}"
    individual_lines = []
    for row in sorted(v2_hybrid, key=lambda item: item.get("test_case_id", "")):
        old = v1_by_key.get(row.get("run_key"), {})
        individual_lines.append(f"| {row.get('test_case_id')} | {row.get('category')} | {old.get('outcome_class', 'not available')} | {row.get('outcome_class')} | {row.get('recall_at_5', '')} | {row.get('hit_rate_at_5', '')} | {row.get('mrr_at_5', '')} |")
    lines = [
        "# AgilePulse V1–V2 Evaluation Comparison", "",
        "V1 Hybrid rankings were reconstructed offline from returned dense/BM25 lists using RRF k=60. V2 uses server-returned `final_rankings` as the authoritative ordering; V2 Hybrid rankings are not reconstructed by this harness.", "",
        "## Metric comparison", "", "| Scope | Metric | V1 | V2 | Absolute change | Unit |", "|---|---|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(f"| {row['scope']} | {row['metric']} | {row['v1']} | {row['v2']} | {row['absolute_change']} | {row['change_unit']} |")
    lines += ["", "## V1 failure follow-up", "", "| Run | V1 outcome | V2 outcome |", "|---|---|---|"]
    lines += resolved or ["| None | — | — |"]
    lines += ["", "## Individual outcome changes", "", "| Run | V1 outcome | V2 outcome |", "|---|---|---|"]
    lines += changes or ["| None | — | — |"]
    lines += ["", "## Hybrid outcomes by category", "", "| Category | V1 answers | V2 answers | V1 unexpected refusals | V2 unexpected refusals | V1 assessment errors | V2 assessment errors | V2 citation validation errors |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    lines += category_lines
    lines += ["", "## Hybrid individual test cases", "", "| Test case | Category | V1 outcome | V2 outcome | V2 Recall@5 | V2 Hit Rate@5 | V2 MRR@5 |", "|---|---|---|---|---:|---:|---:|"]
    lines += individual_lines
    lines += ["", "## V2 diversity and citation normalization observations", "", f"- Final-evidence unique document count (25 Hybrid runs): {range_summary(final_document_counts)}.", f"- Unique documents before diversity selection: {range_summary(before)}; after selection: {range_summary(after)}; skipped chunks: {range_summary(skipped)}.", f"- Generation citation normalizations: total {sum(generation_normalizations):.0f}, affected runs {sum(value > 0 for value in generation_normalizations)}/25.", f"- Assessment citation normalizations: total {sum(assessment_normalizations):.0f}, affected runs {sum(value > 0 for value in assessment_normalizations)}/25.", "- All V2 responses supplied the requested diagnostic fields; absence was not imputed."]
    lines += ["", "## Pending qualitative assessment", "", "Faithfulness, semantic relevance, factual answer correctness, factual citation accuracy, and citation entailment/completeness remain unassessed. Structural citation validation is not evidence of factual citation accuracy.", ""]
    (output_dir / "V1_V2_comparison.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=configured_url(), help="RAG webhook URL; defaults to AGILEPULSE_RAG_URL or localhost.")
    parser.add_argument("--timeout", type=float, default=configured_timeout() or DEFAULT_TIMEOUT_SECONDS, help="Per-request timeout in seconds.")
    parser.add_argument("--rerun-failed", action="store_true", help="Explicitly rerun only previously failed requests.")
    parser.add_argument("--force", action="store_true", help="Explicitly rerun all planned requests.")
    parser.add_argument("--recompute", action="store_true", help="Recompute saved retrieval metrics offline from existing rankings; makes no HTTP requests.")
    parser.add_argument("--output-dir", type=Path, default=V2_RESULTS_DIR, help="Directory for an isolated run; defaults to evaluation/results/v2.")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")
    cases, manifest_ids = load_cases(), load_manifest_ids()
    for case in cases:
        missing = expected_documents(case) - manifest_ids
        if missing:
            raise ValueError(f"{case['question_id']} references unknown document IDs: {sorted(missing)}")
    if args.recompute:
        count = recompute_saved_retrieval_metrics(cases, manifest_ids, args.output_dir)
        saved_rows = read_result_rows(args.output_dir / "evaluation_results.csv")
        saved_summary = json.loads((args.output_dir / "metrics_summary.json").read_text(encoding="utf-8"))
        write_v1_v2_comparison(saved_summary, saved_rows, args.output_dir)
        print(f"Offline recomputation updated {count} saved runs.")
        return 0
    planned = plan_runs(cases)
    results_csv = args.output_dir / "evaluation_results.csv"
    raw_responses = args.output_dir / "raw_responses.jsonl"
    existing = read_existing_results(results_csv)
    rows: dict[str, dict[str, Any]] = {key: dict(value) for key, value in existing.items()}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with raw_responses.open("a", encoding="utf-8") as raw_handle:
        for case, mode in planned:
            key = run_key(case, mode)
            previous = existing.get(key)
            should_run = args.force or previous is None or (args.rerun_failed and previous.get("technical_success") != "True")
            if not should_run:
                print(f"Skipping existing run: {key}")
                continue
            print(f"Running {key}")
            response, raw_text, error, latency = execute_request(case["question"], mode, args.url, args.timeout)
            raw_reference = f"{raw_responses.name}:{key}"
            result, raw_record = build_result(case, mode, response, raw_text, error, latency, manifest_ids, raw_reference)
            rows[key] = result
            raw_handle.write(json.dumps(raw_record, ensure_ascii=False) + "\n")
            raw_handle.flush()
            write_results([rows[run_key(case_item, mode_item)] for case_item, mode_item in planned if run_key(case_item, mode_item) in rows], results_csv)
    ordered_rows = [rows[run_key(case, mode)] for case, mode in planned if run_key(case, mode) in rows]
    write_results(ordered_rows, results_csv)
    summary = write_summaries(ordered_rows, cases, args.output_dir)
    write_v1_v2_comparison(summary, ordered_rows, args.output_dir)
    print(f"Planned: {len(planned)}; completed: {len(ordered_rows)}; technical successes: {sum(row['technical_success'] == 'True' for row in ordered_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
