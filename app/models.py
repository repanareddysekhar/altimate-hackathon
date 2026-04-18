"""Pydantic models for contracts, snapshots, drift results, and alerts."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DriftType(str, Enum):
    SCHEMA = "schema"
    DATA = "data"
    FRESHNESS = "freshness"


class Severity(str, Enum):
    INFO = "info"
    WARN = "warn"
    CRITICAL = "critical"


class ContractColumn(BaseModel):
    name: str
    data_type: str
    required: bool = False
    accepted_values: list[str] = Field(default_factory=list)


class DataQualityRules(BaseModel):
    max_null_rate: dict[str, float] = Field(default_factory=dict)
    freshness_sla_minutes: int | None = None


class DataContract(BaseModel):
    name: str
    version: int = 1
    owner: str
    model: str
    keys: list[str] = Field(default_factory=list)
    schema_def: dict[str, list[ContractColumn]] = Field(alias="schema")
    data_quality: DataQualityRules = Field(default_factory=DataQualityRules)
    downstream_systems: list[str] = Field(default_factory=list)

    @property
    def columns(self) -> list[ContractColumn]:
        return self.schema_def.get("columns", [])


class ContractBundle(BaseModel):
    contracts: list[DataContract] = Field(default_factory=list)


class ColumnProfile(BaseModel):
    name: str
    data_type: str
    null_rate: float = 0.0
    distinct_ratio: float | None = None
    sample_values: list[Any] = Field(default_factory=list)


class DatasetSnapshot(BaseModel):
    contract_name: str
    captured_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    row_count: int
    columns: list[ColumnProfile] = Field(default_factory=list)
    freshness_minutes: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class DriftFinding(BaseModel):
    drift_type: DriftType
    severity: Severity
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
    suggested_fix: str | None = None


class ImpactAssessment(BaseModel):
    summary: str
    affected_downstream_systems: list[str] = Field(default_factory=list)
    broken_contract_assumptions: list[str] = Field(default_factory=list)
    suggested_actions: list[str] = Field(default_factory=list)


class DriftExplanation(BaseModel):
    contract: str
    status: str
    findings: list[DriftFinding] = Field(default_factory=list)
    impact: ImpactAssessment
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SlackAlert(BaseModel):
    channel: str
    text: str
    blocks: list[dict[str, Any]] = Field(default_factory=list)
