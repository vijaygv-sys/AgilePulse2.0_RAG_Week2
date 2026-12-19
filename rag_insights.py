"""Presentation-ready views of the optional AgilePulse V2 RAG diagnostics."""

from __future__ import annotations

from typing import Any, Mapping

from rag_client import RagResponse


def as_mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def optional_count(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def display_value(value: Any, digits: int = 0) -> str:
    """Format observed values without converting missing data into a statistic."""
    if value is None or value == "":
        return "N/A"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def response_status_label(status: str) -> tuple[str, str]:
    labels = {
        "ANSWERED": ("Answered", "success"),
        "REFUSED": ("Refused — insufficient evidence", "info"),
        "ASSESSMENT_ERROR": ("Assessment validation error", "warning"),
        "VALIDATION_ERROR": ("Citation validation error", "warning"),
    }
    return labels.get(status, (status or "Unknown response status", "warning"))


def citation_chunk_ids(citations: Any) -> set[str]:
    return {
        str(item["chunk_id"])
        for item in as_list(citations)
        if isinstance(item, Mapping) and item.get("chunk_id") not in (None, "")
    }


def approved_chunk_ids(approved_evidence: Any) -> set[str]:
    return {
        str(item["chunk_id"])
        for item in as_list(approved_evidence)
        if isinstance(item, Mapping) and item.get("chunk_id") not in (None, "")
    }


def retrieval_overview(response: RagResponse) -> list[dict[str, Any]]:
    diagnostics = as_mapping(response.retrieval_diagnostics)
    final_rankings = as_list(response.final_rankings)
    approved = as_list(response.approved_evidence)
    return [
        {"label": "Dense candidates", "value": optional_count(diagnostics.get("dense_result_count")), "stage": "Parallel retrieval"},
        {"label": "BM25 candidates", "value": optional_count(diagnostics.get("bm25_result_count")), "stage": "Parallel retrieval"},
        {"label": "Unique candidates", "value": optional_count(diagnostics.get("unique_candidates")), "stage": "Candidate fusion"},
        {"label": "Final evidence", "value": response.evidence_count if response.evidence_count is not None else (len(final_rankings) if final_rankings else None), "stage": "Evidence selection"},
        {"label": "Unique documents", "value": optional_count(diagnostics.get("unique_documents_after_selection")), "stage": "Evidence selection"},
        {"label": "Approved evidence", "value": len(approved) if isinstance(response.approved_evidence, list) else None, "stage": "Evidence approval"},
        {"label": "Cited sources", "value": len(response.citations), "stage": "Answer grounding"},
    ]


def ranking_rows(response: RagResponse) -> list[dict[str, Any]]:
    """Join server final rankings to returned approval/citation indicators."""
    approved = approved_chunk_ids(response.approved_evidence)
    cited = citation_chunk_ids(response.citations)
    rows: list[dict[str, Any]] = []
    for entry in as_list(response.final_rankings):
        if not isinstance(entry, Mapping):
            continue
        chunk_id = entry.get("chunk_id")
        rows.append({
            "Final rank": entry.get("final_rank"),
            "Original rank": entry.get("original_rank"),
            "Document ID": entry.get("document_id"),
            "Chunk ID": chunk_id,
            "Team": entry.get("team"),
            "Sprint": entry.get("sprint"),
            "Dense rank": entry.get("dense_rank"),
            "BM25 rank": entry.get("bm25_rank"),
            "RRF score": entry.get("fused_score"),
            "Approved": "Yes" if chunk_id in approved else "—",
            "Cited": "Yes" if chunk_id in cited else "—",
        })
    return rows


def guardrail_values(response: RagResponse) -> list[dict[str, str]]:
    assessment = as_mapping(response.assessment_diagnostics)
    retrieval = as_mapping(response.retrieval_diagnostics)
    diversity = retrieval.get("diversity_enabled")
    diversity_label = "N/A" if diversity is None else ("Enabled" if diversity else "Not enabled")
    after = optional_count(retrieval.get("unique_documents_after_selection"))
    if after is not None:
        diversity_label = f"{diversity_label} · {after} unique document(s)"
    def flag(value: Any) -> str:
        return "Yes" if value is True else ("No" if value is False else "N/A")
    return [
        {"label": "Evidence sufficiency", "value": flag(assessment.get("sufficient"))},
        {"label": "Assessment valid", "value": flag(assessment.get("assessment_valid"))},
        {"label": "Structural citation validation", "value": flag(response.citation_validation_passed)},
        {"label": "Document diversity", "value": diversity_label},
        {"label": "Assessment citation normalization", "value": display_value(response.assessment_citation_normalization_count)},
        {"label": "Generation citation normalization", "value": display_value(response.citation_normalization_count)},
    ]


def usage_values(response: RagResponse) -> list[dict[str, Any]]:
    usage = as_mapping(response.usage)
    egress = usage.get("egress_bytes")
    egress_kb = (float(egress) / 1024) if isinstance(egress, (int, float)) and not isinstance(egress, bool) else None
    return [
        {"label": "API requests", "value": optional_count(usage.get("api_requests"))},
        {"label": "Read units", "value": optional_count(usage.get("read_units"))},
        {"label": "Embedding tokens", "value": optional_count(usage.get("embed_total_tokens"))},
        {"label": "Egress", "value": egress_kb, "suffix": " KB", "digits": 1},
    ]
