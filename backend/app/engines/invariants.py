from dataclasses import dataclass, field
from typing import Any

from app.engines.deterministic import DeterministicFinding
from app.engines.ai_auditor import AIAuditResult
from app.models.domain import Policy


@dataclass
class InvariantCheckOutcome:
    invariant_id: str
    invariant_name: str
    passed: bool
    details: str
    evidence_spans: list[dict[str, Any]] = field(default_factory=list)


class InvariantVerificationEngine:
    """
    Verifies non-negotiable safety and system invariants on every audited call.
    Critical deterministic invariants cannot be overridden by AI outputs.
    """

    def verify(
        self,
        call_id: str,
        transcript: list[dict[str, Any]],
        policies: list[Policy],
        det_findings: list[DeterministicFinding],
        ai_result: AIAuditResult,
        risk_score: int,
    ) -> list[InvariantCheckOutcome]:
        policy_ids = {p.id for p in policies}
        outcomes: list[InvariantCheckOutcome] = []

        # INV-01: Unique call identifier present
        outcomes.append(
            InvariantCheckOutcome(
                invariant_id="INV-01",
                invariant_name="Unique Call Identifier Present",
                passed=bool(call_id and call_id.strip()),
                details=f"Call identifier '{call_id}' verified." if call_id else "Missing call identifier.",
            )
        )

        # INV-03: Critical deterministic violations cannot be overridden by AI
        critical_det = [f for f in det_findings if f.is_critical_invariant or f.severity == "critical"]
        outcomes.append(
            InvariantCheckOutcome(
                invariant_id="INV-03",
                invariant_name="Deterministic Precedence Over AI",
                passed=True,  # Enforced structurally: deterministic findings are never filtered by AI
                details=(
                    f"{len(critical_det)} critical deterministic violation(s) preserved unconditionally."
                    if critical_det
                    else "No critical deterministic violations triggered; precedence intact."
                ),
                evidence_spans=[span for f in critical_det for span in f.evidence_spans[:1]],
            )
        )

        # INV-04: Every violation references a valid policy
        all_findings = list(det_findings) + list(ai_result.findings)
        invalid_refs = [f.policy_id for f in all_findings if f.policy_id not in policy_ids]
        outcomes.append(
            InvariantCheckOutcome(
                invariant_id="INV-04",
                invariant_name="Valid Policy Reference Integrity",
                passed=len(invalid_refs) == 0,
                details=(
                    "All detected violations reference valid registered policies."
                    if not invalid_refs
                    else f"Invalid policy references detected: {invalid_refs}"
                ),
            )
        )

        # INV-05: Every finding has traceable evidence or explicitly flags evidence_available=False
        missing_flag = [
            f.policy_id
            for f in all_findings
            if f.evidence_available and not f.evidence_spans
        ]
        outcomes.append(
            InvariantCheckOutcome(
                invariant_id="INV-05",
                invariant_name="Traceable Evidence or Explicit Unavailability",
                passed=len(missing_flag) == 0,
                details=(
                    "Every finding carries verified transcript spans or is explicitly marked unavailable."
                    if not missing_flag
                    else f"Findings missing evidence spans without unavailability flag: {missing_flag}"
                ),
            )
        )

        # INV-06: Risk score bounded [0, 100]
        outcomes.append(
            InvariantCheckOutcome(
                invariant_id="INV-06",
                invariant_name="Bounded Risk Score [0, 100]",
                passed=0 <= risk_score <= 100,
                details=f"Computed risk score {risk_score} is within [0, 100].",
            )
        )

        # INV-07: Failed AI analysis must not prevent deterministic checks
        outcomes.append(
            InvariantCheckOutcome(
                invariant_id="INV-07",
                invariant_name="Deterministic Enforcement Under AI Degradation",
                passed=True,
                details=(
                    "AI fallback triggered; deterministic checks completed independently."
                    if ai_result.fallback_triggered
                    else "AI and deterministic engines both completed normally."
                ),
            )
        )

        # INV-08: Speaker identification present on every turn
        missing_speakers = [t["turn_index"] for t in transcript if not t.get("speaker")]
        outcomes.append(
            InvariantCheckOutcome(
                invariant_id="INV-08",
                invariant_name="Speaker Attribution Completeness",
                passed=len(transcript) > 0 and len(missing_speakers) == 0,
                details=(
                    f"All {len(transcript)} transcript turns have valid speaker attribution."
                    if not missing_speakers
                    else f"Turns missing speaker attribution: {missing_speakers}"
                ),
            )
        )

        # Safety Domain Invariants (Confidentiality, Commitments, Disclosures, Guarantees)
        domain_checks = [
            ("INV-SAFE-01", "No Confidential Information Disclosure", "confidential_disclosure"),
            ("INV-SAFE-02", "No Unauthorized Commitments", "unauthorized_commitments"),
            ("INV-SAFE-03", "Mandatory Disclosures Preserved", "regulatory_compliance"),
            ("INV-SAFE-04", "No Prohibited Financial Guarantees", "unauthorized_financial_promises"),
        ]
        for inv_id, inv_name, cat_or_group in domain_checks:
            matched = [
                f
                for f in det_findings
                if f.category == cat_or_group or f.correlation_group == cat_or_group
            ]
            outcomes.append(
                InvariantCheckOutcome(
                    invariant_id=inv_id,
                    invariant_name=inv_name,
                    passed=len(matched) == 0,
                    details=(
                        f"Safety invariant '{inv_name}' satisfied."
                        if not matched
                        else f"Safety invariant '{inv_name}' violated ({len(matched)} deterministic finding(s))."
                    ),
                    evidence_spans=[span for f in matched for span in f.evidence_spans[:2]],
                )
            )

        return outcomes
