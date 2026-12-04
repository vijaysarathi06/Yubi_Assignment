from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.domain import Alert, Audit, HumanReview, Violation
from app.schemas.api import HumanReviewCreate


class AlertService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def evaluate_and_create_alerts(
        self,
        audit: Audit,
        violations: list[Violation],
    ) -> list[Alert]:
        created_alerts: list[Alert] = []

        # 1. Critical violation or critical risk threshold alert
        if audit.risk_score >= self.settings.ALERT_CRITICAL_RISK_THRESHOLD or any(
            v.severity == "critical" for v in violations
        ):
            alert = Alert(
                audit_id=audit.id,
                call_id=audit.call_id,
                agent_id=audit.agent_id,
                alert_type="critical_violation",
                severity="critical",
                title=f"Critical Safety Violation on Call {audit.call_id}",
                description=(
                    f"Call {audit.call_id} by agent {audit.agent_id} scored {audit.risk_score}/100 "
                    f"with {len(violations)} violation(s)."
                ),
                review_status="pending_review",
            )
            self.db.add(alert)
            created_alerts.append(alert)

        # 2. High-risk agent / repeated violations check
        if violations:
            since = datetime.now(timezone.utc) - timedelta(hours=24)
            high_risk_count_stmt = select(func.count(Audit.id)).where(
                Audit.agent_id == audit.agent_id,
                Audit.risk_score >= 50,
                Audit.created_at >= since,
            )
            high_risk_count = (await self.db.execute(high_risk_count_stmt)).scalar_one()
            if high_risk_count >= self.settings.ALERT_HIGH_RISK_AGENT_COUNT:
                # Avoid spamming duplicate open high_risk_agent alerts within 1 hour
                recent_agent_alert = (
                    await self.db.execute(
                        select(Alert.id).where(
                            Alert.agent_id == audit.agent_id,
                            Alert.alert_type == "high_risk_agent",
                            Alert.review_status == "pending_review",
                            Alert.created_at >= datetime.now(timezone.utc) - timedelta(hours=1),
                        )
                    )
                ).scalar_one_or_none()
                if recent_agent_alert is None:
                    alert = Alert(
                        audit_id=audit.id,
                        call_id=audit.call_id,
                        agent_id=audit.agent_id,
                        alert_type="high_risk_agent",
                        severity="high",
                        title=f"High-Risk Agent Pattern: {audit.agent_id}",
                        description=(
                            f"Agent {audit.agent_id} has accumulated {high_risk_count} high/critical "
                            f"risk calls in the last 24 hours."
                        ),
                        review_status="pending_review",
                    )
                    self.db.add(alert)
                    created_alerts.append(alert)

        # 3. Sudden spike in violation rate
        window_start = datetime.now(timezone.utc) - timedelta(
            minutes=self.settings.ALERT_SPIKE_WINDOW_MINUTES
        )
        total_recent = (
            await self.db.execute(
                select(func.count(Audit.id)).where(Audit.created_at >= window_start)
            )
        ).scalar_one()
        if total_recent >= 10:
            viol_recent = (
                await self.db.execute(
                    select(func.count(Audit.id)).where(
                        Audit.created_at >= window_start,
                        Audit.overall_status.in_(["violation", "critical_violation"]),
                    )
                )
            ).scalar_one()
            rate = viol_recent / total_recent
            if rate >= self.settings.ALERT_SPIKE_VIOLATION_RATE:
                recent_spike = (
                    await self.db.execute(
                        select(Alert.id).where(
                            Alert.alert_type == "violation_spike",
                            Alert.created_at >= window_start,
                        )
                    )
                ).scalar_one_or_none()
                if recent_spike is None:
                    alert = Alert(
                        audit_id=audit.id,
                        call_id=audit.call_id,
                        agent_id=audit.agent_id,
                        alert_type="violation_spike",
                        severity="high",
                        title="Elevated Violation Rate Spike Detected",
                        description=(
                            f"Violation rate reached {rate:.1%} ({viol_recent}/{total_recent} calls) "
                            f"over the last {self.settings.ALERT_SPIKE_WINDOW_MINUTES} minutes."
                        ),
                        review_status="pending_review",
                    )
                    self.db.add(alert)
                    created_alerts.append(alert)

        return created_alerts

    async def create_processing_failure_alert(self, call_id: str, reason: str) -> Alert:
        alert = Alert(
            audit_id=None,
            call_id=call_id,
            agent_id=None,
            alert_type="processing_failure",
            severity="medium",
            title=f"Call Processing Failure: {call_id}",
            description=reason[:1000],
            review_status="pending_review",
        )
        self.db.add(alert)
        await self.db.commit()
        await self.db.refresh(alert)
        return alert

    async def list_alerts(
        self,
        review_status: str | None = None,
        severity: str | None = None,
        alert_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Alert], int]:
        stmt = select(Alert).options(selectinload(Alert.reviews))
        count_stmt = select(func.count(Alert.id))

        if review_status:
            stmt = stmt.where(Alert.review_status == review_status)
            count_stmt = count_stmt.where(Alert.review_status == review_status)
        if severity:
            stmt = stmt.where(Alert.severity == severity)
            count_stmt = count_stmt.where(Alert.severity == severity)
        if alert_type:
            stmt = stmt.where(Alert.alert_type == alert_type)
            count_stmt = count_stmt.where(Alert.alert_type == alert_type)

        total = (await self.db.execute(count_stmt)).scalar_one()
        stmt = stmt.order_by(Alert.created_at.desc()).limit(limit).offset(offset)
        alerts = list((await self.db.execute(stmt)).scalars().all())
        return alerts, total

    async def submit_review(self, payload: HumanReviewCreate) -> tuple[Alert, HumanReview] | None:
        stmt = (
            select(Alert)
            .options(selectinload(Alert.reviews))
            .where(Alert.id == payload.alert_id)
        )
        alert = (await self.db.execute(stmt)).scalar_one_or_none()
        if alert is None:
            return None

        previous_status = alert.review_status
        alert.review_status = payload.new_status

        # Append immutable review record; original Audit & Violation records remain untouched (Invariant 9)
        review = HumanReview(
            alert_id=alert.id,
            audit_id=alert.audit_id,
            reviewer_id=payload.reviewer_id,
            previous_status=previous_status,
            new_status=payload.new_status,
            notes=payload.notes,
        )
        self.db.add(review)
        await self.db.commit()
        await self.db.refresh(alert)
        await self.db.refresh(review)
        return alert, review
