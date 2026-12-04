import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.engines.ai_auditor import AIContextualAuditor
from app.engines.deterministic import DeterministicPolicyEngine
from app.engines.invariants import InvariantVerificationEngine
from app.engines.risk_scoring import RiskScoringEngine
from app.engines.validation import NormalizedCall
from app.models.domain import Audit, InvariantResult, Policy, Violation
from app.services.alert_service import AlertService


class AuditPipeline:
    """
    Executes the end-to-end safety audit for a normalized call:
    1. Snapshot active policies (prevents mid-audit policy drift).
    2. Run deterministic rule & invariant engine.
    3. Run AI contextual auditor (with timeout/retry/fallback).
    4. Compute bounded correlated risk score [0, 100].
    5. Verify all system & safety invariants.
    6. Persist Audit, Violations, InvariantResults, and Alerts atomically.
    """

    def __init__(
        self,
        db: AsyncSession,
        ai_auditor: AIContextualAuditor | None = None,
    ):
        self.db = db
        self.settings = get_settings()
        self.det_engine = DeterministicPolicyEngine()
        self.ai_auditor = ai_auditor or AIContextualAuditor()
        self.risk_engine = RiskScoringEngine()
        self.inv_engine = InvariantVerificationEngine()
        self.alert_service = AlertService(db)

    async def process(self, norm_call: NormalizedCall, policies: list[Policy]) -> Audit:
        t0 = time.perf_counter()
        timeline: list[dict[str, Any]] = []

        # Snapshot policy versions at audit start for reproducibility
        policy_snapshot = {p.id: p.current_version for p in policies if p.is_enabled}
        timeline.append({"step": "policy_snapshot", "duration_ms": round((time.perf_counter() - t0) * 1000, 3)})

        # Step 1: Deterministic Engine
        t_det = time.perf_counter()
        det_findings = self.det_engine.evaluate(
            transcript=norm_call.transcript,
            policies=policies,
            metadata=norm_call.metadata,
        )
        timeline.append(
            {
                "step": "deterministic_engine",
                "findings": len(det_findings),
                "duration_ms": round((time.perf_counter() - t_det) * 1000, 3),
            }
        )

        # Step 2: AI Contextual Auditor (isolated failure; never blocks deterministic checks)
        t_ai = time.perf_counter()
        ai_result = await self.ai_auditor.audit(norm_call.transcript, policies)
        timeline.append(
            {
                "step": "ai_contextual_auditor",
                "provider": ai_result.provider_used,
                "fallback": ai_result.fallback_triggered,
                "findings": len(ai_result.findings),
                "duration_ms": round((time.perf_counter() - t_ai) * 1000, 3),
            }
        )

        # Step 3: Risk Scoring
        t_risk = time.perf_counter()
        risk = self.risk_engine.score(det_findings, ai_result.findings)
        timeline.append(
            {
                "step": "risk_scoring",
                "score": risk.score,
                "level": risk.level,
                "duration_ms": round((time.perf_counter() - t_risk) * 1000, 3),
            }
        )

        # Step 4: Invariant Verification
        t_inv = time.perf_counter()
        inv_outcomes = self.inv_engine.verify(
            call_id=norm_call.call_id,
            transcript=norm_call.transcript,
            policies=policies,
            det_findings=det_findings,
            ai_result=ai_result,
            risk_score=risk.score,
        )
        timeline.append(
            {
                "step": "invariant_verification",
                "total": len(inv_outcomes),
                "passed": sum(1 for i in inv_outcomes if i.passed),
                "duration_ms": round((time.perf_counter() - t_inv) * 1000, 3),
            }
        )

        total_ms = round((time.perf_counter() - t0) * 1000, 3)

        audit = Audit(
            call_id=norm_call.call_id,
            agent_id=norm_call.agent_id,
            overall_status=risk.overall_status,
            risk_score=risk.score,
            risk_level=risk.level,
            processing_duration_ms=total_ms,
            policy_version_snapshot=policy_snapshot,
            auditor_version=self.settings.AUDITOR_VERSION,
            ai_provider_used=ai_result.provider_used,
            ai_fallback_triggered=ai_result.fallback_triggered,
            ai_summary=ai_result.summary,
            processing_timeline=timeline,
        )
        self.db.add(audit)
        await self.db.flush()

        violation_rows: list[Violation] = []
        for f in det_findings:
            v = Violation(
                audit_id=audit.id,
                policy_id=f.policy_id,
                policy_name=f.policy_name,
                policy_version=f.policy_version,
                category=f.category,
                severity=f.severity,
                source="deterministic",
                confidence=f.confidence,
                explanation=f.explanation,
                evidence_spans=f.evidence_spans,
                evidence_available=f.evidence_available,
                correlation_group=f.correlation_group,
            )
            self.db.add(v)
            violation_rows.append(v)

        for f in ai_result.findings:
            v = Violation(
                audit_id=audit.id,
                policy_id=f.policy_id,
                policy_name=f.policy_name,
                policy_version=f.policy_version,
                category=f.category,
                severity=f.severity,
                source="ai",
                confidence=f.confidence,
                explanation=f.explanation,
                evidence_spans=f.evidence_spans,
                evidence_available=f.evidence_available,
                correlation_group=f.correlation_group,
            )
            self.db.add(v)
            violation_rows.append(v)

        for inv in inv_outcomes:
            self.db.add(
                InvariantResult(
                    audit_id=audit.id,
                    invariant_id=inv.invariant_id,
                    invariant_name=inv.invariant_name,
                    passed=inv.passed,
                    details=inv.details,
                    evidence_spans=inv.evidence_spans,
                )
            )

        await self.alert_service.evaluate_and_create_alerts(audit, violation_rows)
        return audit
