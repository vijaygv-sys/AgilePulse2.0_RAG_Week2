import csv
import tempfile
import unittest
from pathlib import Path

from evaluation.run_evaluation import (
    RESULT_FIELDS,
    diagnostic_observations,
    extract_ranked_documents,
    load_cases,
    normalize_document_id,
    plan_runs,
    read_existing_results,
    retrieval_metrics,
    write_results,
)


MANIFEST_IDS = {"RET-NVA-01", "RISK-TTN-06", "PLAY-TTN-01"}


class EvaluationHarnessTests(unittest.TestCase):
    def test_document_id_normalization_uses_direct_and_dash_chunk_forms_only(self):
        self.assertEqual(normalize_document_id("RET-NVA-01", MANIFEST_IDS), ("RET-NVA-01", "direct"))
        self.assertEqual(normalize_document_id("RET-NVA-01-03", MANIFEST_IDS), ("RET-NVA-01", "dash_chunk"))
        self.assertEqual(normalize_document_id("RET-NVA-01#03", MANIFEST_IDS), (None, "unmapped"))
        self.assertEqual(normalize_document_id("RET-NVA-01-release", MANIFEST_IDS), (None, "unmapped"))

    def test_document_id_is_preferred_over_chunk_identifier(self):
        rankings = [{"document_id": "RISK-TTN-06", "chunk_id": "RET-NVA-01-03"}]
        ranked, source = extract_ranked_documents(rankings, "hybrid", MANIFEST_IDS)
        self.assertEqual(ranked[0]["document_id"], "RISK-TTN-06")
        self.assertIn("document_id:direct", source)

    def test_hybrid_component_lists_are_labelled_as_derived_rrf(self):
        rankings = {
            "dense": [{"chunk_id": "RET-NVA-01-03", "rank": 1}],
            "bm25": [{"chunk_id": "RISK-TTN-06-01", "rank": 1}, {"chunk_id": "RET-NVA-01-03", "rank": 2}],
        }
        ranked, source = extract_ranked_documents(rankings, "hybrid", MANIFEST_IDS)
        self.assertIn("derived_rrf", source)
        self.assertEqual(ranked[0]["document_id"], "RET-NVA-01")
        self.assertEqual(ranked[0]["rank"], 1)

    def test_v2_server_final_rankings_are_authoritative_and_keep_original_rank_for_mrr(self):
        rankings = {"dense": [{"chunk_id": "PLAY-TTN-01-01", "rank": 1}], "bm25": []}
        final_rankings = [
            {"final_rank": 2, "original_rank": 8, "chunk_id": "PLAY-TTN-01-01", "document_id": "PLAY-TTN-01"},
            {"final_rank": 1, "original_rank": 3, "chunk_id": "RISK-TTN-06-01", "document_id": "RISK-TTN-06"},
        ]
        ranked, source = extract_ranked_documents(rankings, "hybrid", MANIFEST_IDS, final_rankings)
        self.assertTrue(source.startswith("server_final_rankings"))
        self.assertEqual([item["document_id"] for item in ranked], ["RISK-TTN-06", "PLAY-TTN-01"])
        metrics, _ = retrieval_metrics({"RISK-TTN-06"}, ranked)
        self.assertAlmostEqual(metrics["mrr_at_5"], 1 / 3)

    def test_v2_diagnostic_depth_checks_and_missing_fields(self):
        response = {
            "final_rankings": [{"final_rank": 1}] * 5,
            "approved_evidence": [{"document_id": "RET-NVA-01"}],
            "assessment_diagnostics": {}, "retrieval_diagnostics": {"candidate_k": 15, "dense_result_count": 15, "bm25_result_count": 14},
            "citation_normalization_count": 2, "citation_normalization_details": [], "assessment_citation_normalization_count": 1,
        }
        checks, missing = diagnostic_observations(response, "hybrid")
        self.assertEqual(missing, [])
        self.assertTrue(checks["hybrid_dense_depth_up_to_15"])
        self.assertTrue(checks["hybrid_bm25_depth_up_to_15"])
        self.assertTrue(checks["final_evidence_max_five"])

    def test_retrieval_metrics_deduplicate_first_five_and_keep_original_mrr_rank(self):
        ranked = [
            {"rank": 1, "document_id": "RET-NVA-01"},
            {"rank": 2, "document_id": "RET-NVA-01"},
            {"rank": 3, "document_id": "RISK-TTN-06"},
            {"rank": 4, "document_id": None},
            {"rank": 5, "document_id": "PLAY-TTN-01"},
        ]
        metrics, reason = retrieval_metrics({"RISK-TTN-06", "PLAY-TTN-01"}, ranked)
        self.assertEqual(reason, "available")
        self.assertEqual(metrics["recall_at_5"], 1.0)
        self.assertEqual(metrics["hit_rate_at_5"], 1.0)
        self.assertAlmostEqual(metrics["mrr_at_5"], 1 / 3)

    def test_unsupported_questions_are_excluded_from_retrieval_metrics(self):
        metrics, reason = retrieval_metrics(set(), [{"rank": 1, "document_id": "RISK-TTN-06"}])
        self.assertEqual(reason, "unsupported_no_expected_documents")
        self.assertTrue(all(value is None for value in metrics.values()))

    def test_plan_contains_thirty_five_runs_with_one_baseline_per_category(self):
        planned = plan_runs(load_cases())
        self.assertEqual(len(planned), 35)
        self.assertEqual(sum(mode == "dense" for _, mode in planned), 5)
        self.assertEqual(sum(mode == "bm25" for _, mode in planned), 5)
        self.assertEqual(sum(mode == "hybrid" for _, mode in planned), 25)

    def test_result_file_round_trip_supports_resumption(self):
        row = {field: "" for field in RESULT_FIELDS}
        row.update({"run_key": "SEM-01::hybrid", "technical_success": "False"})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.csv"
            write_results([row], path)
            recovered = read_existing_results(path)
        self.assertEqual(recovered["SEM-01::hybrid"]["technical_success"], "False")


if __name__ == "__main__":
    unittest.main()
