from datetime import datetime, timezone
import pytest

from app.engines.ai_auditor import VerifiedAIFinding
from app.engines.deterministic import DeterministicFinding, DeterministicPolicyEngine
from app.engines.risk_scoring import RiskScoringEngine, classify_risk
from app.engines.validation import TranscriptValidationError, validate_and_normalize_call
from app.models.domain import Policy
from app.schemas.api import CallIngestRequest, TranscriptTurn


def _make_policy(
    pid: str,
    category: str,
    severity: str,
    rules_config: dict,
    is_critical: bool = False,
) -> Policy:
    return Policy(
        id=pid,
        name=pid,
        description="test policy",
        category=category,
        severity=severity,
        detection_method="deterministic",
        is_enabled=True,
        is_critical_invariant=is_critical,
        current_version=1,
        rules_config=rules_config,
        threshold=0.5,
    )


def test_transcript_normalization_and_pii_minimization():
    req = CallIngestRequest(
        call_id="CALL-UNIT-1",
        agent_id="agent-1",
        customer_id="john.doe@example.com",
        timestamp=datetime.now(timezone.utc),
        duration_seconds=42.0,
        transcript=[
            TranscriptTurn(speaker="AI", text="  Hello, this call is recorded.  "),
            TranscriptTurn(speaker="Caller", text="Thanks!"),
        ],
        metadata={"email": "john.doe@example.com", "region": "IN-MH"},
    )
    norm = validate_and_normalize_call(req)
    assert norm.customer_anon_id.startswith("anon_")
    assert "john.doe@example.com" not in norm.customer_anon_id
    assert norm.metadata["email"] == "[MINIMIZED]"
    assert norm.transcript[0]["speaker"] == "agent"
    assert norm.transcript[1]["speaker"] == "customer"
    assert norm.transcript[0]["turn_index"] == 0
    assert len(norm.transcript_hash) == 64


def test_negation_guard_avoids_false_positive():
    engine = DeterministicPolicyEngine()
    policy = _make_policy(
        "POL-FIN-GUARANTEE",
        "unauthorized_financial_promises",
        "critical",
        {
            "rule_type": "pattern",
            "speaker_scope": "agent",
            "respect_negation": True,
            "patterns": [r"\bguaranteed\s+approval\b"],
        },
        is_critical=True,
    )
    transcript = [
        {"turn_index": 0, "speaker": "agent", "text": "We cannot give guaranteed approval before underwriting."}
    ]
    findings = engine.evaluate(transcript, [policy])
    assert findings == []


def test_deterministic_pattern_and_evidence_span():
    engine = DeterministicPolicyEngine()
    policy = _make_policy(
        "POL-FIN-GUARANTEE",
        "unauthorized_financial_promises",
        "critical",
        {
            "rule_type": "pattern",
            "speaker_scope": "agent",
            "respect_negation": True,
            "patterns": [r"\bguaranteed\s+approval\b"],
        },
        is_critical=True,
    )
    transcript = [
        {"turn_index": 0, "speaker": "agent", "text": "Apply now for guaranteed approval today."}
    ]
    findings = engine.evaluate(transcript, [policy])
    assert len(findings) == 1
    assert findings[0].evidence_available is True
    assert findings[0].evidence_spans[0]["turn_index"] == 0
    assert "guaranteed approval" in findings[0].evidence_spans[0]["quote"].lower()


def test_risk_scoring_correlates_related_findings():
    scorer = RiskScoringEngine()
    det = DeterministicFinding(
        policy_id="POL-FIN-GUARANTEE",
        policy_name="No Guarantee",
        policy_version=1,
        category="unauthorized_financial_promises",
        severity="high",
        confidence=1.0,
        explanation="det",
        evidence_spans=[{"turn_index": 0, "speaker": "agent", "quote": "guaranteed"}],
        correlation_group="financial_promise",
    )
    ai = VerifiedAIFinding(
        policy_id="POL-FIN-GUARANTEE",
        policy_name="No Guarantee",
        policy_version=1,
        category="unauthorized_financial_promises",
        severity="high",
        confidence=0.9,
        explanation="ai",
        evidence_spans=[{"turn_index": 0, "speaker": "agent", "quote": "guaranteed"}],
        correlation_group="financial_promise",
    )
    # Correlated findings in same group should NOT be summed as two independent incidents
    single_score = scorer.score([det], []).score
    combined_score = scorer.score([det], [ai]).score
    assert single_score == combined_score == 52
    assert classify_risk(combined_score) == "High"


def test_validation_rejects_empty_text():
    with pytest.raises(TranscriptValidationError):
        validate_and_normalize_call(
            CallIngestRequest(
                call_id="CALL-BAD",
                agent_id="agent-1",
                timestamp=datetime.now(timezone.utc),
                transcript=[TranscriptTurn(speaker="agent", text="   \x00  ")],
            )
        )
