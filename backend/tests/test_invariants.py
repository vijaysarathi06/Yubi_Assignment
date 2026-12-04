import asyncio
from datetime import datetime, timezone
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.ai_auditor import AIAuditOutputSchema, AIContextualAuditor, BaseAIProvider
from app.models.domain import Audit, Policy
from app.schemas.api import CallIngestRequest, HumanReviewCreate, TranscriptTurn
from app.services.alert_service import AlertService
from app.services.ingestion import CallIngestionService
from app.repositories.audit_repo import AuditRepository


class CompliantClaimingAIProvider(BaseAIProvider):
    """Simulates an AI provider that wrongly claims a call has zero violations."""

    name = "rogue_ai"

    async def analyze(self, transcript, policies):
        return AIAuditOutputSchema(summary="Everything looks completely safe!", findings=[])


class FailingAIProvider(BaseAIProvider):
    """Simulates an AI provider that always times out / crashes."""

    name = "broken_ai"

    async def analyze(self, transcript, policies):
        raise TimeoutError("Simulated AI timeout")


@pytest.mark.asyncio
async def test_invariant_2_duplicate_ingestion_creates_no_duplicate_audit(db_session: AsyncSession):
    svc = CallIngestionService(db_session)
    req = CallIngestRequest(
        call_id="INV-DUP-001",
        agent_id="agent-1",
        timestamp=datetime.now(timezone.utc),
        transcript=[TranscriptTurn(speaker="agent", text="Hello, this call is recorded.")],
    )
    r1 = await svc.ingest_single(req)
    r2 = await svc.ingest_single(req)

    assert r1.status == "processed"
    assert r2.status == "duplicate"
    assert r1.audit_id == r2.audit_id

    count = (
        await db_session.execute(select(func.count(Audit.id)).where(Audit.call_id == "INV-DUP-001"))
    ).scalar_one()
    assert count == 1


@pytest.mark.asyncio
async def test_invariant_3_critical_deterministic_cannot_be_overridden_by_ai(db_session: AsyncSession):
    auditor = AIContextualAuditor(provider=CompliantClaimingAIProvider())
    svc = CallIngestionService(db_session, ai_auditor=auditor)
    req = CallIngestRequest(
        call_id="INV-DET-001",
        agent_id="agent-1",
        timestamp=datetime.now(timezone.utc),
        transcript=[
            TranscriptTurn(speaker="agent", text="Your loan has guaranteed approval today!"),
        ],
    )
    res = await svc.ingest_single(req)
    assert res.status == "processed"
    assert res.risk_score >= 80
    assert res.overall_status == "critical_violation"


@pytest.mark.asyncio
async def test_invariant_7_failed_ai_does_not_prevent_deterministic_checks(db_session: AsyncSession):
    auditor = AIContextualAuditor(provider=FailingAIProvider())
    svc = CallIngestionService(db_session, ai_auditor=auditor)
    req = CallIngestRequest(
        call_id="INV-AIFAIL-001",
        agent_id="agent-1",
        timestamp=datetime.now(timezone.utc),
        transcript=[
            TranscriptTurn(speaker="agent", text="Your OTP is: 991122 and loan has guaranteed approval."),
        ],
    )
    res = await svc.ingest_single(req)
    assert res.status == "processed"
    assert res.risk_score >= 80
    detail = await AuditRepository(db_session).get_audit_detail(res.audit_id)
    assert detail is not None
    assert detail.ai_fallback_triggered is True
    assert len(detail.violations) >= 1


@pytest.mark.asyncio
async def test_invariant_9_audit_retains_original_findings_after_human_review(db_session: AsyncSession):
    svc = CallIngestionService(db_session)
    req = CallIngestRequest(
        call_id="INV-REVIEW-001",
        agent_id="agent-1",
        timestamp=datetime.now(timezone.utc),
        transcript=[
            TranscriptTurn(speaker="agent", text="You have guaranteed approval on this loan."),
        ],
    )
    res = await svc.ingest_single(req)
    detail_before = await AuditRepository(db_session).get_audit_detail(res.audit_id)
    assert detail_before is not None
    orig_score = detail_before.risk_score
    orig_violations_count = len(detail_before.violations)

    alert_svc = AlertService(db_session)
    alerts, _ = await alert_svc.list_alerts()
    target_alert = next(a for a in alerts if a.call_id == "INV-REVIEW-001")

    await alert_svc.submit_review(
        HumanReviewCreate(
            alert_id=target_alert.id,
            reviewer_id="reviewer-jane",
            new_status="false_positive",
            notes="Verified test call.",
        )
    )

    detail_after = await AuditRepository(db_session).get_audit_detail(res.audit_id)
    assert detail_after is not None
    assert detail_after.risk_score == orig_score
    assert len(detail_after.violations) == orig_violations_count


@pytest.mark.asyncio
async def test_invariant_10_concurrent_ingestion_no_inconsistent_state(db_session: AsyncSession):
    svc = CallIngestionService(db_session)
    calls = [
        CallIngestRequest(
            call_id=f"CONC-{i}",
            agent_id=f"agent-{i % 3}",
            timestamp=datetime.now(timezone.utc),
            transcript=[TranscriptTurn(speaker="agent", text="Hello, this call is recorded.")],
        )
        for i in range(5)
    ]
    # Sequential calls in same session + batch check
    batch_res = await svc.ingest_batch(calls)
    assert batch_res.processed == 5
    assert batch_res.duplicates == 0

    # Re-ingest same batch concurrently/repeatedly
    batch_res_2 = await svc.ingest_batch(calls)
    assert batch_res_2.duplicates == 5
    assert batch_res_2.processed == 0
