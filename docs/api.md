# VoiceGuard REST API Reference

Base URL: `http://localhost:8000` (or `http://localhost:3000/api/...` via frontend Nginx proxy). Interactive OpenAPI docs are available at `/docs`.

## Endpoints
- `GET /health` — System health, database connectivity, active AI provider, auditor version.
- `POST /api/v1/calls` — Ingest and audit a single voice-agent call (`201 Created`, `422` on invalid transcript).
- `POST /api/v1/calls/batch` — Ingest up to 500 calls in a single request.
- `POST /api/v1/calls/jsonl` — Ingest newline-delimited JSONL file or raw body.
- `GET /api/v1/calls` — List/search calls (`search`, `agent_id`, `risk_level`, `status`, `start_date`, `end_date`, `limit`, `offset`).
- `GET /api/v1/calls/{call_id}` — Fetch single call record with audit summary.
- `GET /api/v1/audits` — List audit records (`agent_id`, `risk_level`, `status`, `min_risk`, `limit`, `offset`).
- `GET /api/v1/audits/export?format=csv|json` — Export audit reports as CSV or JSON.
- `GET /api/v1/audits/{audit_id}` — Full audit report including transcript, violations, evidence spans, invariant results, and processing timeline.
- `GET /api/v1/policies` — List all policies with version history.
- `POST /api/v1/policies` — Create a new configurable policy.
- `PUT /api/v1/policies/{policy_id}` — Update a policy (automatically creates a new `PolicyVersion`).
- `GET /api/v1/alerts` — List alerts (`review_status`, `severity`, `alert_type`, `limit`, `offset`).
- `POST /api/v1/reviews` — Submit a human review decision (`confirmed_violation`, `false_positive`, `resolved`).
- `GET /api/v1/metrics` — Real-time KPIs, P50/P95/P99 latencies, throughput, AI fallback rate, risk distribution, and violation trends.
