import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_optional_website(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if "://" not in cleaned:
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Website URL must use http or https.")
    if not parsed.hostname or "." not in parsed.hostname:
        raise ValueError("Website must contain a valid domain name (e.g. example.com).")
    return cleaned


class RunCreateRequest(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    website: str | None = Field(default=None, max_length=512)

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("company_name cannot be empty.")
        return cleaned

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        return _normalize_optional_website(value)


class SelectCompanyRequest(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    website: str = Field(..., min_length=1, max_length=512)

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("company_name cannot be empty.")
        return cleaned

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str) -> str:
        normalized = _normalize_optional_website(value)
        if not normalized:
            raise ValueError("A valid company website URL is required.")
        return normalized


class CompetitorRunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_name: str
    website: str | None
    status: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost: Decimal
    stop_reason: str | None
    created_at: datetime
    completed_at: datetime | None
    latest_snapshot_id: uuid.UUID | None = None


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_run_id: uuid.UUID | None = None
    company_name: str
    website: str | None
    status: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    competitor_tokens: int = 0
    combined_total_tokens: int = 0
    model_used: str | None
    estimated_cost: Decimal
    stop_reason: str | None
    created_at: datetime
    completed_at: datetime | None
    latest_snapshot_id: uuid.UUID | None = None
    disambiguation_candidates: list[dict[str, Any]] | None = None
    competitor_runs: list[CompetitorRunSummary] = Field(default_factory=list)


class StepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    step_number: int
    tool_name: str
    input: dict[str, Any] | None
    output: dict[str, Any] | None
    tokens: int
    status: str
    created_at: datetime


class SnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    report_data: dict[str, Any]
    created_at: datetime


class MonitoredCompanyCreate(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    website: str | None = Field(default=None, max_length=512)
    monitoring_enabled: bool = True

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("company_name cannot be empty.")
        return cleaned

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        return _normalize_optional_website(value)


class MonitoredCompanyUpdate(BaseModel):
    website: str | None = Field(default=None, max_length=512)
    monitoring_enabled: bool | None = None

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        return _normalize_optional_website(value)


class MonitoredCompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_name: str
    website: str | None
    monitoring_enabled: bool
    last_run_at: datetime | None
    next_run_at: datetime | None
    created_at: datetime
