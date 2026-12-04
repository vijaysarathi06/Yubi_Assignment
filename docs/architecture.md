# VoiceGuard System Architecture

## Overview
VoiceGuard is designed as a **modular monolith** in Python 3.12+ (FastAPI + SQLAlchemy AsyncIO + PostgreSQL) paired with a React + TypeScript + Tailwind CSS dashboard. This architecture prioritizes strict invariant enforcement, transactional atomicity, and low operational overhead while preserving clean service boundaries for horizontal scaling.

## Pipeline Architecture
```
Client / Voice Agent
       │
       ▼
[FastAPI Gateway] ── Rate Limiter & Size Guard (5 MB)
       │
       ▼
[Call Ingestion Service] ── Validation & Normalization (PII Minimization, SHA-256)
       │                     Duplicate Check (Unique call_id + DB Constraint)
       ▼
[Audit Pipeline]
  ├── 1. Policy Snapshot (isolates mid-audit policy edits)
  ├── 2. Deterministic Policy Engine (regex + negation guard + disclosures + PII leak + prompt injection)
  ├── 3. AI Contextual Auditor (Provider Abstraction + Timeout + Retry + Rate Limit + Mock Fallback)
  ├── 4. Risk Scoring Engine (Correlated Incident Grouping, [0, 100] Bounded)
  └── 5. Invariant Verification Engine (10+ Explicit System & Safety Invariants)
       │
       ▼
[PostgreSQL Persistence] ── Atomic Commit (calls, audits, violations, invariant_results, alerts)
       │
       ▼
[Alert & Human Review Workflow] ── Immutable Audit Findings + Append-Only HumanReview Log
```

## Scaling to 100,000 Daily Calls (and 10x Peak)
- **Daily Workload**: 100,000 calls/day = **1.16 calls/sec average**.
- **Peak Workload (5x multiplier)**: **~5.8 calls/sec** (or **~11.6 calls/sec** at 10x burst).
- **Horizontal Scaling Strategy**:
  1. **Stateless API Tier**: Run multiple Uvicorn/Gunicorn workers behind an L7 load balancer.
  2. **Async Queue Decoupling**: At 10x+ scale with external LLM calls (500–2000ms latency), decouple `POST /api/v1/calls` into an async queue (Redis Streams / RabbitMQ / Kafka) with worker pools consuming batches, while keeping deterministic checks synchronous or sub-10ms.
  3. **Database Scaling**: PostgreSQL connection pooling (`asyncpg` + PgBouncer), time-partitioned `audits` and `calls` tables by month, and read replicas for dashboard analytics.
  4. **AI Cost & Latency Control**: Deterministic pre-filtering + tiered LLM routing (only invoke external LLM when deterministic checks pass or require contextual disambiguation).
