from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.domain import Alert, Audit, Call, Violation
from app.schemas.api import MetricsResponse


class RuntimeMetricsTracker:
    """Thread-safe in-memory tracker for process uptime throughput & failure counts."""

    def __init__(self):
        self._lock = Lock()
        self._started_at = datetime.now(timezone.utc)
        self._recent_latencies: deque[float] = deque(maxlen=5000)
        self._failures = 0
        self._processed = 0

    def record_audit(self, latency_ms: float, ai_fallback: bool = False) -> None:
        with self._lock:
            self._recent_latencies.append(latency_ms)
            self._processed += 1

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1

    @property
    def failures(self) -> int:
        with self._lock:
            return self._failures

    @property
    def throughput_cps(self) -> float:
        with self._lock:
            elapsed = max(1.0, (datetime.now(timezone.utc) - self._started_at).total_seconds())
            return round(self._processed / elapsed, 3)


runtime_metrics = RuntimeMetricsTracker()


def _percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return round(sorted_vals[f], 3)
    return round(sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f), 3)


class MetricsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_metrics(self) -> MetricsResponse:
        total_calls = (await self.db.execute(select(func.count(Call.id)))).scalar_one()
        total_audits = (await self.db.execute(select(func.count(Audit.id)))).scalar_one()
        total_violations = (await self.db.execute(select(func.count(Violation.id)))).scalar_one()
        critical_violations = (
            await self.db.execute(
                select(func.count(Violation.id)).where(Violation.severity == "critical")
            )
        ).scalar_one()

        compliant_audits = (
            await self.db.execute(
                select(func.count(Audit.id)).where(Audit.overall_status == "compliant")
            )
        ).scalar_one()
        compliance_pct = round((compliant_audits / total_audits) * 100.0, 2) if total_audits else 100.0

        # Latencies from persisted audits (accurate across restarts)
        latencies = list(
            (
                await self.db.execute(
                    select(Audit.processing_duration_ms).order_by(Audit.created_at.desc()).limit(5000)
                )
            )
            .scalars()
            .all()
        )
        latencies_sorted = sorted(float(x) for x in latencies)
        avg_lat = round(sum(latencies_sorted) / len(latencies_sorted), 3) if latencies_sorted else 0.0
        p50 = _percentile(latencies_sorted, 50)
        p95 = _percentile(latencies_sorted, 95)
        p99 = _percentile(latencies_sorted, 99)

        fallback_count = (
            await self.db.execute(
                select(func.count(Audit.id)).where(Audit.ai_fallback_triggered.is_(True))
            )
        ).scalar_one()
        ai_fallback_rate = round((fallback_count / total_audits) * 100.0, 2) if total_audits else 0.0

        # Risk distribution
        risk_dist = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
        risk_rows = (
            await self.db.execute(select(Audit.risk_level, func.count(Audit.id)).group_by(Audit.risk_level))
        ).all()
        for level, cnt in risk_rows:
            risk_dist[level] = cnt

        # Violations by category
        cat_rows = (
            await self.db.execute(
                select(Violation.category, func.count(Violation.id)).group_by(Violation.category)
            )
        ).all()
        viol_by_cat = {cat: cnt for cat, cnt in cat_rows}

        # Recent audits for trend chart (grouped by hour or batch)
        recent_audits = list(
            (
                await self.db.execute(
                    select(Audit).order_by(Audit.created_at.asc()).limit(200)
                )
            )
            .scalars()
            .all()
        )
        trends_map: dict[str, dict[str, Any]] = {}
        for a in recent_audits:
            bucket = a.created_at.strftime("%Y-%m-%d %H:00") if a.created_at else "unknown"
            entry = trends_map.setdefault(
                bucket, {"bucket": bucket, "calls": 0, "violations": 0, "critical": 0}
            )
            entry["calls"] += 1
            if a.overall_status in {"violation", "critical_violation", "flagged"}:
                entry["violations"] += 1
            if a.overall_status == "critical_violation":
                entry["critical"] += 1

        # Recent high-risk calls
        high_risk_rows = list(
            (
                await self.db.execute(
                    select(Audit)
                    .where(Audit.risk_score >= 50)
                    .order_by(Audit.created_at.desc())
                    .limit(10)
                )
            )
            .scalars()
            .all()
        )
        recent_high_risk = [
            {
                "audit_id": a.id,
                "call_id": a.call_id,
                "agent_id": a.agent_id,
                "risk_score": a.risk_score,
                "risk_level": a.risk_level,
                "overall_status": a.overall_status,
                "created_at": a.created_at.isoformat(),
            }
            for a in high_risk_rows
        ]

        active_alerts_count = (
            await self.db.execute(
                select(func.count(Alert.id)).where(Alert.review_status == "pending_review")
            )
        ).scalar_one()

        return MetricsResponse(
            total_calls=total_calls,
            total_audits=total_audits,
            total_violations=total_violations,
            critical_violations=critical_violations,
            compliance_percentage=compliance_pct,
            avg_latency_ms=avg_lat,
            p50_latency_ms=p50,
            p95_latency_ms=p95,
            p99_latency_ms=p99,
            throughput_cps=runtime_metrics.throughput_cps,
            ai_fallback_rate=ai_fallback_rate,
            processing_failures=runtime_metrics.failures,
            risk_distribution=risk_dist,
            violation_by_category=viol_by_cat,
            violation_trends=list(trends_map.values()),
            recent_high_risk_calls=recent_high_risk,
            active_alerts_count=active_alerts_count,
        )
