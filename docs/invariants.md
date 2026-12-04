# VoiceGuard System & Safety Invariants

Every audited call is verified against the following non-negotiable invariants:

| ID | Invariant | Enforcement Mechanism |
|---|---|---|
| `INV-01` | Every accepted call has a unique identifier | Pydantic validation + `calls.call_id` UNIQUE constraint |
| `INV-02` | Duplicate ingestion must not create duplicate audit records | Pre-check + `uq_audit_call_id` DB constraint + `IntegrityError` idempotent catch |
| `INV-03` | Critical deterministic violations cannot be overridden by AI | Deterministic findings are evaluated independently and never filtered by AI output |
| `INV-04` | Every violation must reference a valid policy | Foreign key `violations.policy_id -> policies.id` + runtime policy map check |
| `INV-05` | Every finding has traceable evidence or explicit unavailability flag | `evidence_spans` verified against transcript turns; unverified AI quotes flagged `evidence_available=false` |
| `INV-06` | Risk scores always remain between 0 and 100 | Clamped in `RiskScoringEngine` + verified in `InvariantVerificationEngine` |
| `INV-07` | Failed AI analysis must not prevent deterministic checks | `AIContextualAuditor` catches timeouts/errors and falls back without aborting pipeline |
| `INV-08` | Invalid transcripts are rejected or handled per documented rules | `validate_and_normalize_call` rejects empty transcripts, missing speakers, and oversized turns with HTTP 422 |
| `INV-09` | Audit records retain original findings after human review | `HumanReview` appends immutable review rows and updates only `Alert.review_status` |
| `INV-10` | Concurrent processing must not create inconsistent audit states | Transactional unit-of-work + `IntegrityError` rollback & idempotent return |
| `INV-SAFE-01..04` | Domain safety invariants (Confidentiality, Commitments, Disclosures, Guarantees) | Explicit `InvariantResult` rows persisted per audit |
