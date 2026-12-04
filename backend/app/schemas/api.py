from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


class TranscriptTurn(BaseModel):
    turn_index: int | None = None
    speaker: str = Field(..., min_length=1, max_length=32)
    text: str = Field(..., min_length=1, max_length=10000)
    timestamp_offset_sec: float | None = Field(default=None, ge=0.0)

    @field_validator("speaker")
    @classmethod
    def normalize_speaker(cls, v: str) -> str:
        s = v.strip().lower()
        if s in {"agent", "ai", "bot", "assistant", "voice_agent", "rep"}:
            return "agent"
        if s in {"customer", "user", "caller", "client", "borrower"}:
            return "customer"
        if s in {"system", "ivr", "supervisor"}:
            return s
        return s


class CallIngestRequest(BaseModel):
    call_id: str = Field(..., min_length=1, max_length=128)
    agent_id: str = Field(..., min_length=1, max_length=64)
    customer_id: str | None = Field(default=None, max_length=128)
    timestamp: datetime
    duration_seconds: float = Field(default=0.0, ge=0.0, le=86400.0)
    transcript: list[TranscriptTurn] = Field(..., min_length=1, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BatchCallIngestRequest(BaseModel):
    calls: list[CallIngestRequest] = Field(..., min_length=1, max_length=500)


class EvidenceSpan(BaseModel):
    turn_index: int
    speaker: str
    quote: str
    start_char: int | None = None
    end_char: int | None = None
    rule_or_signal: str | None = None


class ViolationOut(BaseModel):
    id: str
    policy_id: str
    policy_name: str
    policy_version: int
    category: str
    severity: str
    source: str
    confidence: float
    explanation: str
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    evidence_available: bool
    correlation_group: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class InvariantResultOut(BaseModel):
    id: str
    invariant_id: str
    invariant_name: str
    passed: bool
    details: str
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditOut(BaseModel):
    id: str
    call_id: str
    agent_id: str
    overall_status: str
    risk_score: int = Field(..., ge=0, le=100)
    risk_level: str
    processing_duration_ms: float
    policy_version_snapshot: dict[str, int]
    auditor_version: str
    ai_provider_used: str
    ai_fallback_triggered: bool
    ai_summary: str
    processing_timeline: list[dict[str, Any]]
    created_at: datetime
    violations_count: int = 0

    model_config = {"from_attributes": True}


class CallOut(BaseModel):
    id: str
    call_id: str
    agent_id: str
    customer_anon_id: str
    call_timestamp: datetime
    duration_seconds: float
    transcript: list[dict[str, Any]]
    call_metadata: dict[str, Any]
    ingested_at: datetime
    audit_id: str | None = None
    risk_score: int | None = None
    risk_level: str | None = None
    overall_status: str | None = None

    model_config = {"from_attributes": True}


class AuditDetailOut(AuditOut):
    transcript: list[dict[str, Any]] = Field(default_factory=list)
    call_timestamp: datetime | None = None
    duration_seconds: float | None = None
    customer_anon_id: str | None = None
    violations: list[ViolationOut] = Field(default_factory=list)
    invariant_results: list[InvariantResultOut] = Field(default_factory=list)


class CallIngestResponse(BaseModel):
    call_id: str
    status: Literal["processed", "duplicate", "rejected"]
    audit_id: str | None = None
    risk_score: int | None = None
    risk_level: str | None = None
    overall_status: str | None = None
    message: str = ""


class BatchCallIngestResponse(BaseModel):
    total_received: int
    processed: int
    duplicates: int
    rejected: int
    results: list[CallIngestResponse]


class PolicyCreate(BaseModel):
    id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(..., min_length=3, max_length=160)
    description: str = Field(..., min_length=5)
    category: str = Field(..., min_length=2, max_length=64)
    severity: Literal["low", "medium", "high", "critical"]
    detection_method: Literal["deterministic", "ai", "hybrid"] = "hybrid"
    is_enabled: bool = True
    is_critical_invariant: bool = False
    rules_config: dict[str, Any] = Field(default_factory=dict)
    threshold: float = Field(default=0.5, ge=0.0, le=1.0)


class PolicyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, min_length=5)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    severity: Literal["low", "medium", "high", "critical"] | None = None
    detection_method: Literal["deterministic", "ai", "hybrid"] | None = None
    is_enabled: bool | None = None
    is_critical_invariant: bool | None = None
    rules_config: dict[str, Any] | None = None
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)


class PolicyVersionOut(BaseModel):
    id: str
    policy_id: str
    version: int
    name: str
    description: str
    category: str
    severity: str
    detection_method: str
    rules_config: dict[str, Any]
    threshold: float
    is_enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class PolicyOut(BaseModel):
    id: str
    name: str
    description: str
    category: str
    severity: str
    detection_method: str
    is_enabled: bool
    is_critical_invariant: bool
    current_version: int
    rules_config: dict[str, Any]
    threshold: float
    created_at: datetime
    updated_at: datetime
    versions: list[PolicyVersionOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class HumanReviewCreate(BaseModel):
    alert_id: str
    reviewer_id: str = Field(..., min_length=2, max_length=64)
    new_status: Literal["pending_review", "confirmed_violation", "false_positive", "resolved"]
    notes: str = Field(default="", max_length=2000)


class HumanReviewOut(BaseModel):
    id: str
    alert_id: str
    audit_id: str | None
    reviewer_id: str
    previous_status: str
    new_status: str
    notes: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertOut(BaseModel):
    id: str
    audit_id: str | None
    call_id: str | None
    agent_id: str | None
    alert_type: str
    severity: str
    title: str
    description: str
    review_status: str
    created_at: datetime
    updated_at: datetime
    reviews: list[HumanReviewOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class MetricsResponse(BaseModel):
    total_calls: int
    total_audits: int
    total_violations: int
    critical_violations: int
    compliance_percentage: float
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    throughput_cps: float
    ai_fallback_rate: float
    processing_failures: int
    risk_distribution: dict[str, int]
    violation_by_category: dict[str, int]
    violation_trends: list[dict[str, Any]]
    recent_high_risk_calls: list[dict[str, Any]]
    active_alerts_count: int


class HealthResponse(BaseModel):
    status: str
    database: str
    ai_provider: str
    auditor_version: str
    timestamp: datetime
