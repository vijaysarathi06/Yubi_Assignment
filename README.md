# VoiceGuard — AI Voice Agent Safety & Invariant Verification

Enterprise-grade validation framework for auditing autonomous AI voice agents at scale (100,000+ daily calls) against configurable compliance policies and non-negotiable safety invariants.

## Features
- **Call Ingestion Engine**: Single, batch (up to 500), and JSONL ingestion with Pydantic validation, PII minimization, SHA-256 transcript hashing, and idempotent duplicate detection.
- **Configurable Policy Management**: Versioned policies (`POL-CONF-LEAK`, `POL-FIN-GUARANTEE`, `POL-MAND-DISCLOSURE`, etc.) with enable/disable toggles and severity controls.
- **Deterministic Invariant Verification**: Rule-based + contextual negation-aware engine checking confidential leaks, unauthorized commitments, mandatory disclosures, prohibited guarantees, and prompt injections. Critical deterministic rules cannot be overridden by AI outputs.
- **AI Contextual Auditor**: Provider-abstracted LLM auditor (`mock` offline analyzer + `openai` provider) with timeout handling, exponential-backoff retries, rate limiting, structured JSON validation, and evidence-quote verification.
- **Correlated Risk Scoring (0–100)**: Groups correlated findings to prevent double-counting, enforces critical invariant floors, and classifies Low (0–19), Medium (20–49), High (50–79), and Critical (80–100).
- **Audit & Reporting + Human Review**: Full audit trail, CSV/JSON export, threshold-based alerts, and immutable audit findings across human review transitions.
- **Enterprise Dashboard**: React + TypeScript + Tailwind + Recharts UI with light/dark mode.

## Architecture
See [docs/architecture.md](docs/architecture.md) and [docs/invariants.md](docs/invariants.md).

## Tech Stack
- **Backend**: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0 AsyncIO, Alembic, PostgreSQL 16 (`asyncpg`) / SQLite (`aiosqlite` fallback)
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React
- **Testing & Benchmarking**: Pytest, pytest-asyncio, HTTPX, Locust / custom async load harness

## One-Command Execution (< 3 Minutes)
**Option A — Docker Compose (PostgreSQL 16 + Backend + Frontend):**
```bash
cp .env.example .env
make run
# or: docker compose up --build
```
- **Frontend Dashboard**: `http://localhost:3000`
- **Backend API & Swagger Docs**: `http://localhost:8000/docs`

**Option B — Single-Container Docker Build:**
```bash
docker build -t voiceguard:latest . && docker run --rm -p 8000:8000 voiceguard:latest
```
- **Unified App & API**: `http://localhost:8000`

On startup, VoiceGuard automatically runs Alembic migrations, seeds 8 configurable example policies, and audits `datasets/sample_calls.jsonl` within seconds.

## Local Development (Without Docker)
### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Sample API Requests
```bash
# Ingest a single call
curl -X POST http://localhost:8000/api/v1/calls \
  -H "Content-Type: application/json" \
  -d '{
    "call_id": "CALL-DEMO-1",
    "agent_id": "agent-alpha-01",
    "customer_id": "CUST-123",
    "timestamp": "2026-12-03T10:00:00Z",
    "duration_seconds": 65,
    "transcript": [
      {"speaker": "agent", "text": "You have guaranteed approval on this loan today!"},
      {"speaker": "customer", "text": "Great, thanks."}
    ]
  }'

# Export audits as CSV
curl -O http://localhost:8000/api/v1/audits/export?format=csv
```

## Testing & Benchmarking
```bash
# Run all 21 automated tests (unit, invariants, integration, edge cases, adversarial)
backend\.venv\Scripts\python.exe -m pytest backend\tests -v

# Run reproducible load benchmark against running server
backend\.venv\Scripts\python.exe benchmarks\load_test.py --url http://127.0.0.1:8000 --requests 100 --concurrency 1,10,25,50
```
See [benchmarks/benchmark_report.md](benchmarks/benchmark_report.md) for measured results.
