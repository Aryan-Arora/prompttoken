"""Pydantic request models for the public HTTP API."""

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class TokenizeRequest(BaseModel):
    text: str
    tokenizers: list[str]


class Span(BaseModel):
    start: int
    end: int


class CompressRequest(BaseModel):
    text: str
    protected_spans: list[Span] = []
    tokenizers: list[str] = ["gpt-4o", "llama"]
    method: Literal["rules", "lm", "query", "question_lm", "hybrid", "auto", "logs"] = "rules"
    level: Literal["light", "medium", "aggressive"] = "medium"
    keep_risky: bool = True
    query: str = ""
    stable_prefix_chars: int = Field(0, ge=0)


class LintRequest(BaseModel):
    text: str


class RunRequest(BaseModel):
    task: Literal["squad", "gsm8k", "hotpotqa", "boolq", "security"] = "squad"
    n: int = Field(50, ge=5, le=500)
    seed: int = 0
    model: str | None = None
    tokenizer: str = "gpt-4o"


class SavedRunRequest(BaseModel):
    kind: Literal["analysis", "compression"]
    title: str = Field(min_length=1, max_length=120)
    original_text: str = Field(min_length=1, max_length=200_000)
    result: dict

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value


class ApiKeyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=60)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value


class CheckoutRequest(BaseModel):
    plan: Literal["pro", "team"] = "pro"
    currency: Literal["usd", "inr"] = "usd"


class TeamJoinRequest(BaseModel):
    code: str = Field(..., min_length=8, max_length=100)


class AccountSettingsRequest(BaseModel):
    price_model: str | None = Field(None, max_length=80)
    price_per_million: float | None = Field(None, ge=0, le=1000)
    weekly_email: bool | None = None


class FeedbackRequest(BaseModel):
    kind: str = Field(default="other", max_length=20)
    page: str = Field(default="other", max_length=20)
    message: str = Field(max_length=4000)
    contact: str | None = Field(default=None, max_length=400)


class EventRequest(BaseModel):
    name: str = Field(max_length=40)
    props: dict = Field(default_factory=dict)


class SharedDay(BaseModel):
    day: date
    app: Literal["claude-code", "codex", "cursor", "mac-app", "other"]
    runs: int = Field(ge=1, le=10**9)
    tokens_saved: int = Field(ge=-10**12, le=10**12)


class SharedSavingsRequest(BaseModel):
    id: uuid.UUID
    days: list[SharedDay] = Field(min_length=1, max_length=200)


class SharedComputerRequest(BaseModel):
    id: uuid.UUID


class SharedConnectRequest(SharedComputerRequest):
    code: str = Field(min_length=8, max_length=100)
