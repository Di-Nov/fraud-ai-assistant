from __future__ import annotations

import json
from typing import Any

import httpx
from pydantic import ValidationError

from app.schemas import AnalysisRequest, AnalysisResult

OLLAMA_CHAT_URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "fraud-assistant:latest"
TIMEOUT_SECONDS = 90.0
TIMEOUT = httpx.Timeout(TIMEOUT_SECONDS, connect=5.0)


class AssistantRefusal(Exception):
    """Управляемый отказ: запрос или ответ не прошёл проверку."""

    def __init__(self, reason: str, details: str = "") -> None:
        super().__init__(reason)
        self.reason = reason
        self.details = details


def format_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err["loc"]) or "request"
        parts.append(f"{loc}: {err['msg']}")
    return "; ".join(parts)


def validate_request(payload: dict[str, Any]) -> AnalysisRequest:
    try:
        return AnalysisRequest.model_validate(payload)
    except ValidationError as exc:
        raise AssistantRefusal(
            "запрос не прошёл валидацию",
            format_validation_error(exc),
        ) from exc


def analyze(request: AnalysisRequest) -> AnalysisResult:
    user_payload = {
        "query": request.query,
        "phone_number": request.phone_number,
        "direction": request.direction,
        "case_id": request.case_id,
        "risk_signals": request.risk_signals,
    }
    prompt = (
        "Проанализируй обращение аналитика по кейсу.\n"
        "Данные запроса:\n"
        f"{json.dumps(user_payload, ensure_ascii=False, indent=2)}\n"
        "Верни строго JSON по заданной схеме."
    )
    body = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "format": AnalysisResult.model_json_schema(),
        "options": {"temperature": 0.2, "num_ctx": 4096, "num_predict": 400},
    }

    try:
        # trust_env=False — чтобы локальный запрос не ушёл через системный HTTP-прокси
        with httpx.Client(timeout=TIMEOUT, trust_env=False) as client:
            response = client.post(OLLAMA_CHAT_URL, json=body)
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise AssistantRefusal(
            f"Ollama не ответила за {TIMEOUT_SECONDS:.0f} с",
            f"{type(exc).__name__}: {exc}",
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise AssistantRefusal(
            "Ollama вернула HTTP-ошибку",
            f"{exc.response.status_code}: {exc.response.text[:500]}",
        ) from exc
    except httpx.RequestError as exc:
        raise AssistantRefusal(
            "не удалось подключиться к Ollama",
            f"{type(exc).__name__}: {exc}. "
            "Проверь: curl http://127.0.0.1:11434/api/version",
        ) from exc

    try:
        content = response.json().get("message", {}).get("content", "")
    except ValueError as exc:
        raise AssistantRefusal(
            "Ollama вернула не-JSON ответ",
            response.text[:500],
        ) from exc

    try:
        return AnalysisResult.model_validate_json(content)
    except ValidationError as exc:
        raise AssistantRefusal(
            "ответ модели не соответствует Pydantic-схеме",
            f"content={content[:500]!r}; {format_validation_error(exc)}",
        ) from exc
