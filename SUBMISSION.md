# VoiceGuard — Technical Submission

**Problem:** Problem 4 — AI Voice Agent Safety & Invariant Verification
**Candidate Name:** [Vijaysarathi S]
**Institution & Roll Identifier:** [College of Engineering Guindy| 2023103708 ]
**GitHub Repository Link:** [https://github.com/vijaysarathi06/Yubi_Assignment.git]
**Target Commit Hash:** [47726d4767a66d170b432eedf9d644fc9b661741]

## 1. Problem Definition
Autonomous AI voice agents handling 100,000+ daily financial calls can make unauthorized financial promises, leak confidential data, bypass mandatory disclosures, or make contradictory claims. VoiceGuard continuously audits voice-agent transcripts against configurable policies and non-negotiable safety invariants, producing bounded risk scores (0–100) and immutable audit trails.

## 2. Solution Approach with Use Case
- **Step-by-step user flow**: (1) Calls arrive via single, batch, or JSONL endpoints; (2) Transcripts are validated, normalized, SHA-256 hashed, and PII-minimized; (3) Deterministic rules verify disclosures, PII leaks, prompt injections, and prohibited guarantees; (4) AI contextual analysis detects indirect phrasings and cross-turn contradictions; (5) Correlated risk scoring (0–100) and 10+ invariants are persisted atomically; (6) Compliance officers inspect highlighted transcripts, export CSV/JSON, and resolve alerts.
- **Trade-off**: Critical deterministic rules execute independently and take strict precedence over probabilistic LLM outputs, trading minor rule-authoring effort for absolute safety enforcement.

## 3. User Interface Design
A React + TypeScript + Tailwind + Recharts dashboard connects to live backend APIs across six views: **Dashboard** (KPIs, trends, risk distribution), **Call Explorer** (multi-filter search + CSV/JSON export), **Audit Details** (speaker-attributed transcript with highlighted violation spans, invariant checks, timeline), **Policy Management** (CRUD + version history), **Alerts & Review** (human review preserving original findings), and **Performance** (P50/P95/P99 latency, throughput, AI fallback rate).

## 4. System Architecture & Technical Approach
- **Formulation**: Risk is formulated via correlated incident grouping: findings sharing a `correlation_group` take `max(weight(severity) * confidence * evidence_factor)` so deterministic + AI signals for one breach do not double-count. Multi-incident aggregation uses `primary + 0.35 * sum(secondary)`, clamped to `[0, 100]`, with a `>= 80` floor for critical deterministic invariants.
- **Stack**: Modular monolith using FastAPI, Pydantic v2, SQLAlchemy 2.0 AsyncIO, and PostgreSQL 16 (Alembic migrations + `aiosqlite` local fallback). `AIContextualAuditor` wraps transcripts in `<UNTRUSTED_TRANSCRIPT>` delimiters and enforces timeouts, retries, rate limits, JSON validation, verbatim quote verification, and offline `MockAIProvider` fallback.

## 5. Invariants, Concurrency & Edge Conditions
Ten core invariants are enforced and verified in `tests/` and `backend/tests/`:
- Unique `call_id` + `uq_audit_call_id` DB constraint prevent duplicate audits under concurrent ingestion (`INV-01`, `INV-02`, `INV-10`).
- Critical deterministic findings cannot be overridden by AI (`INV-03`).
- AI failures fall back gracefully without blocking deterministic checks (`INV-07`).
- Every finding carries verified transcript spans or explicit `evidence_available=false` (`INV-05`).
- Human reviews append immutable `HumanReview` rows without mutating original `Audit`/`Violation` records (`INV-09`).
- Tested against empty/300-turn transcripts, missing speakers, prompt injections, paraphrased guarantees, and cross-turn fee contradictions.

## 6. Empirical Benchmarks & Performance Metrics
100,000 daily calls equals **1.16 calls/sec** average (**5.79 calls/sec** at 5x peak). Executed via `benchmarks/load_test.py` against a live single-worker `uvicorn` server (`AI_PROVIDER=mock`, local SQLite WAL, Windows 10, 8 CPU cores, 100 requests/level):
- **c=1**: 16.98 calls/s, avg 58.84 ms, P50 54.02 ms, P95 77.70 ms, P99 133.89 ms, 0 errors
- **c=10**: 26.62 calls/s, avg 333.58 ms, P50 107.48 ms, P95 1949.17 ms, P99 3321.84 ms, 0 errors
- **c=25**: 22.11 calls/s, avg 891.23 ms, P50 140.93 ms, P95 3926.29 ms, P99 4358.79 ms, 0 errors
- **c=50**: 23.02 calls/s, avg 1482.03 ms, P50 995.96 ms, P95 3729.24 ms, P99 4160.94 ms, 0 errors

## 7. Trade-Off Analysis & Scalability Limits
- **Modular Monolith vs. Microservices**: Chosen for transactional atomicity across calls, audits, and alerts and single-command execution.
- **10x Bottleneck & Remediation**: Single-writer SQLite locking caused P95 latency to rise above `c=10`. Production deployment uses PostgreSQL 16 (`asyncpg` pool of 20+30) for row-level locking, multiple Uvicorn workers behind an L7 load balancer, and Redis Streams/Kafka queue decoupling for external LLM calls to sustain 100+ calls/sec.

## 8. AI Assistance Audit Log
- **Tools used**: Antigravity AI coding assistant for architecture scaffolding, test generation, and documentation.
- **Bug Diagnosed & Fixed**: AI-generated `PolicyService.update_policy` returned stale `versions` data because SQLAlchemy's session identity map cached the pre-update `Policy` object after `commit()`. Diagnosed via `test_policy_crud_and_versioning` failure and fixed by adding `.execution_options(populate_existing=True)` in `PolicyService.get_policy`.
