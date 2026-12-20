from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_PHONE_RE = re.compile(r"^\+\d{10,15}$")
_CASE_RE = re.compile(r"^CASE-\d{4,}$")


class AnalysisRequest(BaseModel):
    """Запрос аналитика к ассистенту (5 полей)."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(description="Вопрос аналитика обычным языком")
    phone_number: str | None = Field(default=None, description="Номер в формате E.164")
    direction: Literal["incoming", "outgoing", "unknown"] | None = Field(
        default=None, description="Направление вызовов"
    )
    case_id: str | None = Field(default=None, description="ID кейса, например CASE-1042")
    risk_signals: list[str] = Field(
        default_factory=list, description="Наблюдаемые признаки подозрительной активности"
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = " ".join(value.split()).strip()
        if len(value) < 8:
            raise ValueError("query слишком короткий: опишите ситуацию (минимум 8 символов)")
        if len(value) > 1000:
            raise ValueError("query длиннее 1000 символов: сократите описание")
        return value

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = re.sub(r"[\s\-()]", "", value)
        if not _PHONE_RE.fullmatch(normalized):
            raise ValueError("phone_number должен быть в формате E.164, например +79991234567")
        return normalized

    @field_validator("case_id")
    @classmethod
    def validate_case_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not _CASE_RE.fullmatch(normalized):
            raise ValueError("case_id должен иметь вид CASE-1042")
        return normalized

    @field_validator("risk_signals")
    @classmethod
    def validate_signals(cls, value: list[str]) -> list[str]:
        cleaned = [" ".join(item.split()) for item in value if item and item.strip()]
        if len(cleaned) > 20:
            raise ValueError("risk_signals: не более 20 признаков")
        return cleaned

    @model_validator(mode="after")
    def require_context(self) -> "AnalysisRequest":
        has_identifier = bool(self.phone_number or self.case_id)
        has_context = bool(self.risk_signals) or self.direction in ("incoming", "outgoing")
        if not (has_identifier or has_context):
            raise ValueError(
                "недостаточно данных: укажите phone_number или case_id, "
                "direction или risk_signals"
            )
        return self


class AnalysisResult(BaseModel):
    """Структурированный ответ ассистента (5 полей)."""

    model_config = ConfigDict(extra="forbid")

    verdict: Literal["suspicious", "not_suspicious", "insufficient_data"]
    risk_score: int = Field(ge=0, le=100, description="Оценка риска 0..100")
    signs: list[str] = Field(default_factory=list, description="Признаки из запроса")
    summary: str = Field(min_length=1, max_length=1000, description="Краткое объяснение")
    needs_human_review: bool = Field(description="Нужна ли проверка специалистом")
