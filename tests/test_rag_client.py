import json
import socket
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from rag_client import DEFAULT_RAG_URL, MAX_QUESTION_LENGTH, RagClient, RagClientError, configured_timeout, configured_url


class FakeHttpResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def read(self):
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


class RagClientTests(unittest.TestCase):
    def test_successful_hybrid_request_and_response_normalization(self):
        payload = {
            "question": "What blocked Titan?",
            "retrieval_mode": "hybrid",
            "status": "ANSWERED",
            "answer": "Titan had dependency friction [RISK-TTN-06].",
            "citations": [{"document_id": "RISK-TTN-06", "team": "Titan"}],
            "limitations": ["Synthetic narrative."],
            "citation_validation_passed": True,
            "evidence_count": 2,
            "usage": {"read_units": 1},
            "rankings": [{"document_id": "RISK-TTN-06", "score": 0.9}],
            "final_rankings": [{"final_rank": 1, "chunk_id": "RISK-TTN-06-03", "document_id": "RISK-TTN-06"}],
            "approved_evidence": [{"citation_id": "E1", "chunk_id": "RISK-TTN-06-03"}],
            "assessment_diagnostics": {"sufficient": True, "assessment_valid": True},
            "retrieval_diagnostics": {"dense_result_count": 15, "bm25_result_count": 15},
            "citation_normalization_count": 1,
            "assessment_citation_normalization_count": 2,
        }
        with patch("rag_client.urlopen", return_value=FakeHttpResponse(payload)) as mocked_open:
            response = RagClient(url="http://example.test/webhook", timeout=12).ask("  What blocked Titan?  ")

        request = mocked_open.call_args.args[0]
        self.assertEqual(mocked_open.call_args.kwargs["timeout"], 12)
        self.assertEqual(json.loads(request.data.decode("utf-8")), {"question": "What blocked Titan?", "retrieval_mode": "hybrid"})
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(response.status, "ANSWERED")
        self.assertEqual(response.citations[0]["document_id"], "RISK-TTN-06")
        self.assertEqual(response.evidence_count, 2)
        self.assertEqual(response.final_rankings[0]["chunk_id"], "RISK-TTN-06-03")
        self.assertTrue(response.assessment_diagnostics["sufficient"])
        self.assertEqual(response.citation_normalization_count, 1)
        self.assertEqual(response.assessment_citation_normalization_count, 2)
        self.assertEqual(response.raw_payload["status"], "ANSWERED")
        self.assertGreaterEqual(response.latency_ms, 0)

    def test_refusal_is_a_valid_response(self):
        payload = {"status": "REFUSED", "answer": "The corpus does not contain that evidence.", "citations": []}
        with patch("rag_client.urlopen", return_value=FakeHttpResponse(payload)):
            response = RagClient(url="http://example.test", timeout=1).ask("Who caused the delay?")
        self.assertEqual(response.status, "REFUSED")
        self.assertEqual(response.question, "Who caused the delay?")
        self.assertEqual(response.retrieval_mode, "hybrid")

    def test_empty_and_overlong_questions_are_rejected_without_request(self):
        client = RagClient(url="http://example.test", timeout=1)
        with patch("rag_client.urlopen") as mocked_open:
            with self.assertRaises(ValueError):
                client.ask("  ")
            with self.assertRaises(ValueError):
                client.ask("x" * (MAX_QUESTION_LENGTH + 1))
        mocked_open.assert_not_called()

    def test_malformed_response_is_handled(self):
        with patch("rag_client.urlopen", return_value=FakeHttpResponse({"answer": "Missing status"})):
            with self.assertRaisesRegex(RagClientError, "missing a status"):
                RagClient(url="http://example.test", timeout=1).ask("Question")

    def test_connectivity_and_http_errors_are_user_safe(self):
        with patch("rag_client.urlopen", side_effect=URLError(socket.timeout("late"))):
            with self.assertRaisesRegex(RagClientError, "unavailable or timed out"):
                RagClient(url="http://example.test", timeout=1).ask("Question")
        with patch("rag_client.urlopen", side_effect=HTTPError("http://example.test", 502, "Bad Gateway", {}, None)):
            with self.assertRaisesRegex(RagClientError, "HTTP 502"):
                RagClient(url="http://example.test", timeout=1).ask("Question")

    def test_environment_defaults_and_invalid_timeout(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(configured_url(), DEFAULT_RAG_URL)
            self.assertEqual(configured_timeout(), 60.0)
        with patch.dict("os.environ", {"AGILEPULSE_RAG_URL": " http://localhost:9999/rag ", "AGILEPULSE_RAG_TIMEOUT": "invalid"}, clear=True):
            self.assertEqual(configured_url(), "http://localhost:9999/rag")
            self.assertEqual(configured_timeout(), 60.0)


if __name__ == "__main__":
    unittest.main()
