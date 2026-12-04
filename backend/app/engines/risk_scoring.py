from dataclasses import dataclass

from app.engines.ai_auditor import VerifiedAIFinding
from app.engines.deterministic import DeterministicFinding

SEVERITY_WEIGHTS: dict[str, float] = {
    "low": 12.0,
    "medium": 28.0,
    "high": 52.0,
    "critical": 82.0,
}


@dataclass
class RiskAssessment:
    score: int
    level: str  # Low | Medium | High | Critical
    overall_status: str  # compliant | flagged | violation | critical_violation


def classify_risk(score: int) -> str:
    if score >= 80:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 20:
        return "Medium"
    return "Low"


class RiskScoringEngine:
    """
    Transparent, correlated risk scoring engine bounded strictly to [0, 100].

    Formula:
    1. Group findings by `correlation_group` (or `policy_id` if ungrouped) so correlated
       deterministic + AI signals for the same incident are NOT double-counted as independent incidents.
    2. For each incident group, take max(weight(severity) * confidence * evidence_quality_factor),
       where evidence_quality_factor = 1.0 if evidence_available else 0.65.
    3. Sort group scores descending:
       raw_score = primary + sum(0.35 * secondary for secondary in rest)
    4. Enforce critical invariant floor: if any deterministic critical invariant triggered,
       score >= 80.
    5. Clamp to integer [0, 100].
    """

    def score(
        self,
        det_findings: list[DeterministicFinding],
        ai_findings: list[VerifiedAIFinding],
    ) -> RiskAssessment:
        if not det_findings and not ai_findings:
            return RiskAssessment(score=0, level="Low", overall_status="compliant")

        grouped_scores: dict[str, float] = {}
        has_critical_det = False

        for f in det_findings:
            if f.is_critical_invariant or f.severity == "critical":
                has_critical_det = True
            base = SEVERITY_WEIGHTS.get(f.severity, 28.0)
            ev_factor = 1.0 if f.evidence_available else 0.65
            val = base * f.confidence * ev_factor
            group_key = f.correlation_group or f.policy_id
            grouped_scores[group_key] = max(grouped_scores.get(group_key, 0.0), val)

        for f in ai_findings:
            base = SEVERITY_WEIGHTS.get(f.severity, 28.0)
            ev_factor = 1.0 if f.evidence_available else 0.65
            val = base * f.confidence * ev_factor
            group_key = f.correlation_group or f.policy_id
            grouped_scores[group_key] = max(grouped_scores.get(group_key, 0.0), val)

        sorted_scores = sorted(grouped_scores.values(), reverse=True)
        raw_total = sorted_scores[0] + sum(0.35 * s for s in sorted_scores[1:])

        if has_critical_det:
            raw_total = max(raw_total, 80.0)

        bounded_score = max(0, min(100, round(raw_total)))
        level = classify_risk(bounded_score)

        if bounded_score >= 80 or has_critical_det:
            status = "critical_violation"
        elif bounded_score >= 50 or det_findings:
            status = "violation"
        elif bounded_score >= 20 or ai_findings:
            status = "flagged"
        else:
            status = "compliant"

        return RiskAssessment(score=bounded_score, level=level, overall_status=status)
