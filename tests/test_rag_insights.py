import unittest

from rag_client import RagResponse
from rag_insights import guardrail_values, ranking_rows, retrieval_overview, response_status_label, usage_values


def response(**overrides):
    payload = {
        "question": "What blocked delivery?", "retrieval_mode": "hybrid", "status": "ANSWERED", "answer": "Grounded answer [E1].",
        "citations": [{"citation_id": "E1", "chunk_id": "RISK-TTN-06-03", "document_id": "RISK-TTN-06"}], "limitations": [],
        "citation_validation_passed": True, "validation_error": None, "evidence_count": 5,
        "usage": {"api_requests": 2, "read_units": 3, "embed_total_tokens": 21, "egress_bytes": 2048}, "rankings": {},
        "final_rankings": [{"final_rank": 1, "original_rank": 2, "chunk_id": "RISK-TTN-06-03", "document_id": "RISK-TTN-06", "team": "Titan", "sprint": "Sprint 06", "dense_rank": 4, "bm25_rank": 1, "fused_score": 0.03}],
        "approved_evidence": [{"citation_id": "E1", "chunk_id": "RISK-TTN-06-03"}],
        "assessment_diagnostics": {"sufficient": True, "assessment_valid": True},
        "retrieval_diagnostics": {"dense_result_count": 15, "bm25_result_count": 15, "unique_candidates": 26, "unique_documents_after_selection": 5, "diversity_enabled": True},
        "citation_normalization_count": 0, "citation_normalization_details": [], "assessment_citation_normalization_count": 1, "raw_payload": {}, "latency_ms": 1234.5,
    }
    payload.update(overrides)
    return RagResponse(**payload)


class RagInsightsTests(unittest.TestCase):
    def test_overview_and_ranking_indicators_use_v2_fields(self):
        result = response()
        overview = {item["label"]: item["value"] for item in retrieval_overview(result)}
        self.assertEqual(overview["Dense candidates"], 15)
        self.assertEqual(overview["Approved evidence"], 1)
        row = ranking_rows(result)[0]
        self.assertEqual(row["Approved"], "Yes")
        self.assertEqual(row["Cited"], "Yes")
        self.assertEqual(row["RRF score"], 0.03)

    def test_missing_v2_fields_remain_unavailable(self):
        result = response(final_rankings=None, approved_evidence=None, retrieval_diagnostics=None, usage=None)
        overview = {item["label"]: item["value"] for item in retrieval_overview(result)}
        self.assertIsNone(overview["Dense candidates"])
        self.assertIsNone(overview["Approved evidence"])
        self.assertEqual(ranking_rows(result), [])
        self.assertEqual(usage_values(result)[3]["value"], None)

    def test_guardrails_and_status_handle_refusal(self):
        result = response(status="REFUSED", citation_validation_passed=None, assessment_diagnostics={"sufficient": False, "assessment_valid": True})
        values = {item["label"]: item["value"] for item in guardrail_values(result)}
        self.assertEqual(values["Evidence sufficiency"], "No")
        self.assertEqual(values["Structural citation validation"], "N/A")
        self.assertEqual(response_status_label("REFUSED")[0], "Refused — insufficient evidence")


if __name__ == "__main__":
    unittest.main()
