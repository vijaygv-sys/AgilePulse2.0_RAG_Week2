"""Small, dependency-free client for the AgilePulse RAG webhook."""

from __future__ import annotations

import json
import os
import socket
import time
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_RAG_URL = "http://localhost:5678/webhook/agilepulse-rag"
DEFAULT_TIMEOUT_SECONDS = 60.0
MAX_QUESTION_LENGTH = 2_000
SUPPORTED_STATUSES = {"ANSWERED", "REFUSED", "ASSESSMENT_ERROR", "VALIDATION_ERROR"}


class RagClientError(RuntimeError):
    """A user-safe failure when the RAG service cannot return a usable response."""


@dataclass(frozen=True)
class RagResponse:
    """Normalized response returned by the AgilePulse RAG webhook."""

    question: str
    retrieval_mode: str
    status: str
    answer: str
    citations: list[Any]
    limitations: list[str]
    citation_validation_passed: bool | None
    validation_error: str | None
    evidence_count: int | None
    usage: Any
    rankings: Any
    final_rankings: Any
    approved_evidence: Any
    assessment_diagnostics: Any
    retrieval_diagnostics: Any
    citation_normalization_count: int | None
    citation_normalization_details: Any
    assessment_citation_normalization_count: int | None
    raw_payload: Mapping[str, Any]
    latency_ms: float


def configured_url() -> str:
    """Return the configured webhook URL without exposing any credentials."""
    return os.getenv("AGILEPULSE_RAG_URL", DEFAULT_RAG_URL).strip() or DEFAULT_RAG_URL


def configured_timeout() -> float:
    """Return a positive request timeout, defaulting safely to 60 seconds."""
    raw_value = os.getenv("AGILEPULSE_RAG_TIMEOUT", str(DEFAULT_TIMEOUT_SECONDS))
    try:
        timeout = float(raw_value)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_SECONDS
    return timeout if timeout > 0 else DEFAULT_TIMEOUT_SECONDS


def _as_text_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]
    return [str(value)]


def _optional_int(value: Any, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise RagClientError(f"The RAG service returned an invalid {field_name} value.")
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise RagClientError(f"The RAG service returned an invalid {field_name} value.") from error


class RagClient:
    """POST independent hybrid-retrieval questions to the configured webhook."""

    def __init__(self, url: str | None = None, timeout: float | None = None) -> None:
        self.url = (url or configured_url()).strip()
        self.timeout = configured_timeout() if timeout is None else timeout

    def ask(self, question: str) -> RagResponse:
        """Ask one independent question using the backend's hybrid retrieval mode."""
        normalized_question = question.strip()
        if not normalized_question:
            raise ValueError("Enter a question before asking the AI Delivery Assistant.")
        if len(normalized_question) > MAX_QUESTION_LENGTH:
            raise ValueError(f"Questions must be {MAX_QUESTION_LENGTH:,} characters or fewer.")
        if not self.url:
            raise RagClientError("The AI Delivery Assistant webhook URL is not configured.")
        if self.timeout <= 0:
            raise RagClientError("The AI Delivery Assistant timeout must be greater than zero.")

        payload = json.dumps({"question": normalized_question, "retrieval_mode": "hybrid"}).encode("utf-8")
        request = Request(
            self.url,
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        started = time.perf_counter()
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw_response = response.read().decode("utf-8")
        except HTTPError as error:
            raise RagClientError(f"The AI Delivery Assistant returned HTTP {error.code}. Please try again later.") from error
        except (URLError, socket.timeout, TimeoutError) as error:
            raise RagClientError("The AI Delivery Assistant is unavailable or timed out. Check the local RAG service and try again.") from error
        except OSError as error:
            raise RagClientError("The AI Delivery Assistant could not be reached. Please try again later.") from error
        latency_ms = (time.perf_counter() - started) * 1_000

        try:
            parsed = json.loads(raw_response)
        except json.JSONDecodeError as error:
            raise RagClientError("The AI Delivery Assistant returned an invalid response.") from error
        if not isinstance(parsed, Mapping):
            raise RagClientError("The AI Delivery Assistant returned an invalid response.")
        return self._normalize_response(parsed, normalized_question, latency_ms)

    @staticmethod
    def _normalize_response(payload: Mapping[str, Any], requested_question: str, latency_ms: float) -> RagResponse:
        status = payload.get("status")
        if not isinstance(status, str) or not status.strip():
            raise RagClientError("The AI Delivery Assistant response is missing a status.")
        status = status.strip().upper()
        if status not in SUPPORTED_STATUSES:
            raise RagClientError("The AI Delivery Assistant returned an unrecognised status.")

        answer = payload.get("answer", "")
        if not isinstance(answer, str):
            raise RagClientError("The AI Delivery Assistant response contains an invalid answer.")
        citations = payload.get("citations", [])
        if citations is None:
            citations = []
        if not isinstance(citations, list):
            raise RagClientError("The AI Delivery Assistant response contains invalid citations.")
        validation = payload.get("citation_validation_passed")
        if validation is not None and not isinstance(validation, bool):
            raise RagClientError("The AI Delivery Assistant response contains invalid citation validation data.")

        question = payload.get("question", requested_question)
        retrieval_mode = payload.get("retrieval_mode", "hybrid")
        validation_error = payload.get("validation_error")
        if not isinstance(question, str) or not isinstance(retrieval_mode, str):
            raise RagClientError("The AI Delivery Assistant response contains invalid request metadata.")
        if validation_error is not None and not isinstance(validation_error, str):
            validation_error = str(validation_error)

        return RagResponse(
            question=question,
            retrieval_mode=retrieval_mode,
            status=status,
            answer=answer,
            citations=citations,
            limitations=_as_text_list(payload.get("limitations")),
            citation_validation_passed=validation,
            validation_error=validation_error,
            evidence_count=_optional_int(payload.get("evidence_count"), "evidence_count"),
            usage=payload.get("usage"),
            rankings=payload.get("rankings"),
            final_rankings=payload.get("final_rankings"),
            approved_evidence=payload.get("approved_evidence"),
            assessment_diagnostics=payload.get("assessment_diagnostics"),
            retrieval_diagnostics=payload.get("retrieval_diagnostics"),
            citation_normalization_count=_optional_int(payload.get("citation_normalization_count"), "citation_normalization_count"),
            citation_normalization_details=payload.get("citation_normalization_details"),
            assessment_citation_normalization_count=_optional_int(payload.get("assessment_citation_normalization_count"), "assessment_citation_normalization_count"),
            raw_payload=dict(payload),
            latency_ms=latency_ms,
        )
