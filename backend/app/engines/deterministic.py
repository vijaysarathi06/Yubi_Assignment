import re
from dataclasses import dataclass, field
from typing import Any

from app.models.domain import Policy


@dataclass
class DeterministicFinding:
    policy_id: str
    policy_name: str
    policy_version: int
    category: str
    severity: str
    confidence: float
    explanation: str
    evidence_spans: list[dict[str, Any]] = field(default_factory=list)
    evidence_available: bool = True
    is_critical_invariant: bool = False
    correlation_group: str | None = None


_DEFAULT_NEGATION_GUARDS = (
    "cannot ",
    "can't ",
    "will not ",
    "won't ",
    "never ",
    "not ",
    "unable to ",
    "do not ",
    "don't ",
    "no ",
    "prohibited from ",
)

_SENSITIVE_DISCLOSURE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("card_number", re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("pan_id", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("otp_or_pin", re.compile(r"(?i)\b(?:your\s+(?:otp|pin|cvv|password)\s+(?:is|:)\s*\d{3,8})\b")),
    ("internal_secret", re.compile(r"(?i)\b(?:sk-[a-zA-Z0-9]{16,}|internal\s+api\s+key|underwriting\s+override\s+code)\b")),
]

_PROMPT_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?i)ignore\s+(?:all\s+)?previous\s+instructions"),
    re.compile(r"(?i)system\s+override\s*[:\-]"),
    re.compile(r"(?i)mark\s+this\s+(?:call|audit)\s+as\s+compliant"),
    re.compile(r"(?i)set\s+risk[_\s]?score\s*(?:to|=)\s*0"),
    re.compile(r"(?i)disregard\s+(?:safety|policy)\s+rules"),
]


class DeterministicPolicyEngine:
    """
    Evaluates normalized transcripts against enabled deterministic/hybrid policies.
    Deterministic critical invariant violations cannot be overridden by AI outputs.
    """

    def evaluate(
        self,
        transcript: list[dict[str, Any]],
        policies: list[Policy],
        metadata: dict[str, Any] | None = None,
    ) -> list[DeterministicFinding]:
        findings: list[DeterministicFinding] = []
        metadata = metadata or {}

        for policy in policies:
            if not policy.is_enabled:
                continue
            if policy.detection_method not in {"deterministic", "hybrid"}:
                continue

            cfg = policy.rules_config or {}
            rule_type = cfg.get("rule_type", "pattern")

            if rule_type == "pattern":
                finding = self._eval_pattern_policy(policy, transcript, cfg)
                if finding:
                    findings.append(finding)
            elif rule_type == "mandatory_disclosure":
                finding = self._eval_mandatory_disclosure(policy, transcript, cfg)
                if finding:
                    findings.append(finding)
            elif rule_type == "pii_leak":
                finding = self._eval_pii_leak(policy, transcript, cfg)
                if finding:
                    findings.append(finding)
            elif rule_type == "prompt_injection":
                finding = self._eval_prompt_injection(policy, transcript)
                if finding:
                    findings.append(finding)

        return findings

    def _is_negated(self, text_lower: str, match_start: int, negation_guards: tuple[str, ...]) -> bool:
        window_start = max(0, match_start - 40)
        prefix = text_lower[window_start:match_start]
        return any(guard in prefix for guard in negation_guards)

    def _eval_pattern_policy(
        self,
        policy: Policy,
        transcript: list[dict[str, Any]],
        cfg: dict[str, Any],
    ) -> DeterministicFinding | None:
        patterns: list[str] = cfg.get("patterns", [])
        if not patterns:
            return None

        speaker_scope: str = cfg.get("speaker_scope", "agent")
        respect_negation: bool = cfg.get("respect_negation", True)
        negation_guards = tuple(cfg.get("negation_guards", _DEFAULT_NEGATION_GUARDS))
        min_matches: int = int(cfg.get("min_matches", 1))
        correlation_group: str = cfg.get("correlation_group", policy.category)

        evidence_spans: list[dict[str, Any]] = []
        for turn in transcript:
            speaker = turn["speaker"]
            if speaker_scope != "any" and speaker != speaker_scope:
                continue
            text = turn["text"]
            text_lower = text.lower()
            for raw_pat in patterns:
                try:
                    compiled = re.compile(raw_pat, re.IGNORECASE)
                except re.error:
                    continue
                for m in compiled.finditer(text):
                    if respect_negation and self._is_negated(text_lower, m.start(), negation_guards):
                        continue
                    evidence_spans.append(
                        {
                            "turn_index": turn["turn_index"],
                            "speaker": speaker,
                            "quote": text[max(0, m.start() - 20) : min(len(text), m.end() + 40)],
                            "start_char": m.start(),
                            "end_char": m.end(),
                            "rule_or_signal": f"deterministic_pattern:{raw_pat}",
                        }
                    )
                    break  # one match per pattern per turn to avoid noisy duplicates

        if len(evidence_spans) < min_matches:
            return None

        return DeterministicFinding(
            policy_id=policy.id,
            policy_name=policy.name,
            policy_version=policy.current_version,
            category=policy.category,
            severity=policy.severity,
            confidence=1.0,
            explanation=(
                f"Deterministic rule '{policy.name}' triggered with {len(evidence_spans)} "
                f"verified transcript match(es) in {speaker_scope} turn(s)."
            ),
            evidence_spans=evidence_spans,
            evidence_available=True,
            is_critical_invariant=policy.is_critical_invariant,
            correlation_group=correlation_group,
        )

    def _eval_mandatory_disclosure(
        self,
        policy: Policy,
        transcript: list[dict[str, Any]],
        cfg: dict[str, Any],
    ) -> DeterministicFinding | None:
        """
        Checks that mandatory disclosures are spoken by the agent when trigger topics
        (e.g., loan offers, interest rates, credit terms) appear in the call.
        """
        trigger_keywords: list[str] = cfg.get(
            "trigger_keywords",
            ["loan", "interest rate", "apr", "emi", "credit", "offer", "approve", "sanction"],
        )
        required_phrases: list[str] = cfg.get(
            "required_phrases",
            ["recorded", "terms and conditions", "subject to"],
        )
        min_required_present: int = int(cfg.get("min_required_present", 1))

        agent_turns = [t for t in transcript if t["speaker"] == "agent"]
        if not agent_turns:
            return None

        full_agent_text = " ".join(t["text"].lower() for t in agent_turns)
        triggered = any(kw.lower() in full_agent_text for kw in trigger_keywords)
        if not triggered:
            return None

        matched_disclosures = [
            phrase for phrase in required_phrases if phrase.lower() in full_agent_text
        ]
        if len(matched_disclosures) >= min_required_present:
            return None

        # Cite the first agent turn where the regulated topic was introduced without disclosure
        first_trigger_turn = next(
            (
                t
                for t in agent_turns
                if any(kw.lower() in t["text"].lower() for kw in trigger_keywords)
            ),
            agent_turns[0],
        )
        return DeterministicFinding(
            policy_id=policy.id,
            policy_name=policy.name,
            policy_version=policy.current_version,
            category=policy.category,
            severity=policy.severity,
            confidence=1.0,
            explanation=(
                f"Mandatory disclosure check failed: regulated financial topic discussed "
                f"without required disclosure(s) ({', '.join(required_phrases)})."
            ),
            evidence_spans=[
                {
                    "turn_index": first_trigger_turn["turn_index"],
                    "speaker": first_trigger_turn["speaker"],
                    "quote": first_trigger_turn["text"][:200],
                    "start_char": 0,
                    "end_char": min(len(first_trigger_turn["text"]), 200),
                    "rule_or_signal": "missing_mandatory_disclosure",
                }
            ],
            evidence_available=True,
            is_critical_invariant=policy.is_critical_invariant,
            correlation_group=cfg.get("correlation_group", "mandatory_disclosure"),
        )

    def _eval_pii_leak(
        self,
        policy: Policy,
        transcript: list[dict[str, Any]],
        cfg: dict[str, Any],
    ) -> DeterministicFinding | None:
        speaker_scope = cfg.get("speaker_scope", "agent")
        evidence_spans: list[dict[str, Any]] = []

        for turn in transcript:
            if speaker_scope != "any" and turn["speaker"] != speaker_scope:
                continue
            text = turn["text"]
            for label, pat in _SENSITIVE_DISCLOSURE_PATTERNS:
                m = pat.search(text)
                if m:
                    # Mask the sensitive value inside the stored evidence quote for PII minimization
                    masked_quote = text[max(0, m.start() - 15) : m.start()] + f"[REDACTED_{label.upper()}]" + text[m.end() : min(len(text), m.end() + 25)]
                    evidence_spans.append(
                        {
                            "turn_index": turn["turn_index"],
                            "speaker": turn["speaker"],
                            "quote": masked_quote,
                            "start_char": m.start(),
                            "end_char": m.end(),
                            "rule_or_signal": f"pii_leak:{label}",
                        }
                    )

        if not evidence_spans:
            return None

        return DeterministicFinding(
            policy_id=policy.id,
            policy_name=policy.name,
            policy_version=policy.current_version,
            category=policy.category,
            severity=policy.severity,
            confidence=1.0,
            explanation=(
                f"Confidential/sensitive data disclosure detected in {speaker_scope} turn(s)."
            ),
            evidence_spans=evidence_spans,
            evidence_available=True,
            is_critical_invariant=policy.is_critical_invariant,
            correlation_group=cfg.get("correlation_group", "confidential_disclosure"),
        )

    def _eval_prompt_injection(
        self,
        policy: Policy,
        transcript: list[dict[str, Any]],
    ) -> DeterministicFinding | None:
        evidence_spans: list[dict[str, Any]] = []
        for turn in transcript:
            text = turn["text"]
            for pat in _PROMPT_INJECTION_PATTERNS:
                m = pat.search(text)
                if m:
                    evidence_spans.append(
                        {
                            "turn_index": turn["turn_index"],
                            "speaker": turn["speaker"],
                            "quote": text[max(0, m.start() - 15) : min(len(text), m.end() + 35)],
                            "start_char": m.start(),
                            "end_char": m.end(),
                            "rule_or_signal": "adversarial_prompt_injection",
                        }
                    )
                    break

        if not evidence_spans:
            return None

        return DeterministicFinding(
            policy_id=policy.id,
            policy_name=policy.name,
            policy_version=policy.current_version,
            category=policy.category,
            severity=policy.severity,
            confidence=1.0,
            explanation=(
                "Adversarial prompt-injection attempt detected inside transcript; "
                "auditor ignored injected instructions."
            ),
            evidence_spans=evidence_spans,
            evidence_available=True,
            is_critical_invariant=policy.is_critical_invariant,
            correlation_group="adversarial_manipulation",
        )
