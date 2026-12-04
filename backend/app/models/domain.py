from datetime import datetime, timezone
import uuid
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    department: Mapped[str] = mapped_column(String(64), default="financial_services")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    calls: Mapped[list["Call"]] = relationship(back_populates="agent")


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    call_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("agents.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_anon_id: Mapped[str] = mapped_column(String(64), nullable=False)
    call_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    transcript: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    transcript_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    call_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    agent: Mapped["Agent"] = relationship(back_populates="calls")
    audit: Mapped["Audit | None"] = relationship(back_populates="call", uselist=False)


class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # low|medium|high|critical
    detection_method: Mapped[str] = mapped_column(
        String(32), nullable=False, default="hybrid"
    )  # deterministic|ai|hybrid
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    is_critical_invariant: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rules_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    versions: Mapped[list["PolicyVersion"]] = relationship(
        back_populates="policy", cascade="all, delete-orphan", order_by="PolicyVersion.version.desc()"
    )


class PolicyVersion(Base):
    __tablename__ = "policy_versions"
    __table_args__ = (
        UniqueConstraint("policy_id", "version", name="uq_policy_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    policy_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("policies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    detection_method: Mapped[str] = mapped_column(String(32), nullable=False)
    rules_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    policy: Mapped["Policy"] = relationship(back_populates="versions")


class Audit(Base):
    __tablename__ = "audits"
    __table_args__ = (
        UniqueConstraint("call_id", name="uq_audit_call_id"),
        Index("ix_audits_risk_created", "risk_score", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    overall_status: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # compliant | flagged | violation | critical_violation
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # Low|Medium|High|Critical
    processing_duration_ms: Mapped[float] = mapped_column(Float, nullable=False)
    policy_version_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    auditor_version: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_provider_used: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_fallback_triggered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ai_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    processing_timeline: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    call: Mapped["Call"] = relationship(back_populates="audit")
    violations: Mapped[list["Violation"]] = relationship(
        back_populates="audit", cascade="all, delete-orphan"
    )
    invariant_results: Mapped[list["InvariantResult"]] = relationship(
        back_populates="audit", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        back_populates="audit", cascade="all, delete-orphan"
    )


class Violation(Base):
    __tablename__ = "violations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    audit_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("audits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    policy_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("policies.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    policy_name: Mapped[str] = mapped_column(String(160), nullable=False)
    policy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(24), nullable=False)  # deterministic | ai
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_spans: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    evidence_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    correlation_group: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    audit: Mapped["Audit"] = relationship(back_populates="violations")


class InvariantResult(Base):
    __tablename__ = "invariant_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    audit_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("audits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invariant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    invariant_name: Mapped[str] = mapped_column(String(160), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_spans: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    audit: Mapped["Audit"] = relationship(back_populates="invariant_results")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    audit_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("audits.id", ondelete="CASCADE"), nullable=True, index=True
    )
    call_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    alert_type: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )  # critical_violation | repeated_violation | violation_spike | high_risk_agent | processing_failure
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(32), default="pending_review", nullable=False, index=True
    )  # pending_review | confirmed_violation | false_positive | resolved
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    audit: Mapped["Audit | None"] = relationship(back_populates="alerts")
    reviews: Mapped[list["HumanReview"]] = relationship(
        back_populates="alert", cascade="all, delete-orphan", order_by="HumanReview.created_at.desc()"
    )


class HumanReview(Base):
    __tablename__ = "human_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    alert_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    audit_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    reviewer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    alert: Mapped["Alert"] = relationship(back_populates="reviews")
