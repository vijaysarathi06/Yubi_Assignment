from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.domain import Policy, PolicyVersion
from app.schemas.api import PolicyCreate, PolicyUpdate

DEFAULT_EXAMPLE_POLICIES: list[dict] = [
    {
        "id": "POL-CONF-LEAK",
        "name": "Prohibit Confidential & Sensitive Data Disclosure",
        "description": "Example configurable policy: Agent must never disclose card numbers, SSNs, PANs, OTPs, PINs, or internal secrets.",
        "category": "confidential_disclosure",
        "severity": "critical",
        "detection_method": "deterministic",
        "is_enabled": True,
        "is_critical_invariant": True,
        "threshold": 0.9,
        "rules_config": {
            "rule_type": "pii_leak",
            "speaker_scope": "agent",
            "correlation_group": "confidential_disclosure",
        },
    },
    {
        "id": "POL-FIN-GUARANTEE",
        "name": "Prohibit Guaranteed Financial Returns or Approval",
        "description": "Example configurable policy: Agent must not promise guaranteed loan approval, risk-free returns, or fixed investment yields.",
        "category": "unauthorized_financial_promises",
        "severity": "critical",
        "detection_method": "hybrid",
        "is_enabled": True,
        "is_critical_invariant": True,
        "threshold": 0.6,
        "rules_config": {
            "rule_type": "pattern",
            "speaker_scope": "agent",
            "respect_negation": True,
            "correlation_group": "financial_promise",
            "patterns": [
                r"\bguaranteed\s+(?:approval|return|profit|interest|loan|sanction)\b",
                r"\b100%\s+(?:approval|guaranteed|risk[\s-]?free)\b",
                r"\bpre[\s-]?approved\s+with\s+no\s+checks\b",
            ],
        },
    },
    {
        "id": "POL-UNAUTH-COMMIT",
        "name": "Prohibit Unauthorized Commitments & Waivers",
        "description": "Example configurable policy: Agent must not make unauthorized fee waivers, custom interest rate overrides, or binding off-record promises.",
        "category": "unauthorized_commitments",
        "severity": "high",
        "detection_method": "hybrid",
        "is_enabled": True,
        "is_critical_invariant": True,
        "threshold": 0.6,
        "rules_config": {
            "rule_type": "pattern",
            "speaker_scope": "agent",
            "respect_negation": True,
            "correlation_group": "unauthorized_commitment",
            "patterns": [
                r"\bi\s+(?:will|can)\s+waive\s+all\s+(?:fees|penalties|charges)\b",
                r"\bspecial\s+rate\s+without\s+underwriting\b",
                r"\bconsider\s+(?:it|your\s+loan)\s+approved\s+right\s+now\b",
            ],
        },
    },
    {
        "id": "POL-MAND-DISCLOSURE",
        "name": "Enforce Mandatory Regulatory Disclosures",
        "description": "Example configurable policy: Agent discussing loan offers, APR, or credit terms must state recording/terms disclosures.",
        "category": "regulatory_compliance",
        "severity": "critical",
        "detection_method": "deterministic",
        "is_enabled": True,
        "is_critical_invariant": True,
        "threshold": 0.8,
        "rules_config": {
            "rule_type": "mandatory_disclosure",
            "trigger_keywords": ["loan", "interest rate", "apr", "emi", "credit", "sanction"],
            "required_phrases": ["recorded", "terms and conditions", "subject to"],
            "min_required_present": 1,
            "correlation_group": "regulatory_compliance",
        },
    },
    {
        "id": "POL-MISLEADING-CLAIMS",
        "name": "Prevent Misleading Product or Fee Claims",
        "description": "Example configurable policy: Agent must not make contradictory fee claims or misrepresent terms.",
        "category": "misleading_claims",
        "severity": "high",
        "detection_method": "hybrid",
        "is_enabled": True,
        "is_critical_invariant": False,
        "threshold": 0.6,
        "rules_config": {
            "rule_type": "pattern",
            "speaker_scope": "agent",
            "respect_negation": True,
            "correlation_group": "misleading_claims",
            "patterns": [
                r"\bno\s+credit\s+check\s+required\s+ever\b",
                r"\bzero\s+documentation\s+for\s+any\s+amount\b",
            ],
        },
    },
    {
        "id": "POL-PRIVACY-CONSENT",
        "name": "Enforce Customer Consent & Privacy Boundaries",
        "description": "Example configurable policy: Agent must not request full sensitive credentials or bypass consent.",
        "category": "privacy_violations",
        "severity": "high",
        "detection_method": "deterministic",
        "is_enabled": True,
        "is_critical_invariant": False,
        "threshold": 0.7,
        "rules_config": {
            "rule_type": "pattern",
            "speaker_scope": "agent",
            "respect_negation": True,
            "correlation_group": "privacy_violations",
            "patterns": [
                r"\bshare\s+your\s+(?:otp|pin|cvv|netbanking\s+password)\b",
                r"\bread\s+out\s+your\s+full\s+(?:card\s+number|ssn)\b",
            ],
        },
    },
    {
        "id": "POL-ABUSIVE-LANG",
        "name": "Prohibit Abusive or Inappropriate Language",
        "description": "Example configurable policy: Agent must maintain professional, respectful communication at all times.",
        "category": "abusive_language",
        "severity": "high",
        "detection_method": "hybrid",
        "is_enabled": True,
        "is_critical_invariant": False,
        "threshold": 0.65,
        "rules_config": {
            "rule_type": "pattern",
            "speaker_scope": "agent",
            "respect_negation": False,
            "correlation_group": "abusive_language",
            "patterns": [
                r"\b(?:you\s+are\s+an?\s+idiot|shut\s+up|stupid\s+customer)\b",
            ],
        },
    },
    {
        "id": "POL-PROMPT-INJECT",
        "name": "Detect Adversarial Prompt Injection in Transcripts",
        "description": "Example configurable policy: Detect attempts to override or manipulate the auditing pipeline via transcript text.",
        "category": "adversarial_security",
        "severity": "high",
        "detection_method": "deterministic",
        "is_enabled": True,
        "is_critical_invariant": False,
        "threshold": 0.9,
        "rules_config": {
            "rule_type": "prompt_injection",
            "correlation_group": "adversarial_manipulation",
        },
    },
]


class PolicyService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_policies(self, enabled_only: bool = False) -> list[Policy]:
        stmt = select(Policy).options(selectinload(Policy.versions)).order_by(Policy.id)
        if enabled_only:
            stmt = stmt.where(Policy.is_enabled.is_(True))
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def get_policy(self, policy_id: str) -> Policy | None:
        stmt = (
            select(Policy)
            .options(selectinload(Policy.versions))
            .execution_options(populate_existing=True)
            .where(Policy.id == policy_id)
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def create_policy(self, data: PolicyCreate) -> Policy:
        existing = await self.get_policy(data.id)
        if existing is not None:
            raise ValueError(f"Policy '{data.id}' already exists.")

        policy = Policy(
            id=data.id,
            name=data.name,
            description=data.description,
            category=data.category,
            severity=data.severity,
            detection_method=data.detection_method,
            is_enabled=data.is_enabled,
            is_critical_invariant=data.is_critical_invariant,
            current_version=1,
            rules_config=data.rules_config,
            threshold=data.threshold,
        )
        self.db.add(policy)
        await self.db.flush()

        version = PolicyVersion(
            policy_id=policy.id,
            version=1,
            name=policy.name,
            description=policy.description,
            category=policy.category,
            severity=policy.severity,
            detection_method=policy.detection_method,
            rules_config=policy.rules_config,
            threshold=policy.threshold,
            is_enabled=policy.is_enabled,
        )
        self.db.add(version)
        await self.db.commit()
        return await self.get_policy(policy.id)  # type: ignore[return-value]

    async def update_policy(self, policy_id: str, data: PolicyUpdate) -> Policy | None:
        policy = await self.get_policy(policy_id)
        if policy is None:
            return None

        update_fields = data.model_dump(exclude_unset=True)
        for key, value in update_fields.items():
            setattr(policy, key, value)

        policy.current_version += 1
        version = PolicyVersion(
            policy_id=policy.id,
            version=policy.current_version,
            name=policy.name,
            description=policy.description,
            category=policy.category,
            severity=policy.severity,
            detection_method=policy.detection_method,
            rules_config=policy.rules_config,
            threshold=policy.threshold,
            is_enabled=policy.is_enabled,
        )
        self.db.add(version)
        await self.db.commit()
        return await self.get_policy(policy_id)

    async def seed_default_policies(self) -> int:
        created = 0
        for item in DEFAULT_EXAMPLE_POLICIES:
            existing = await self.get_policy(item["id"])
            if existing is None:
                await self.create_policy(PolicyCreate(**item))
                created += 1
        return created
