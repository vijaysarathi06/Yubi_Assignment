from datetime import datetime, timezone
import json
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_and_metrics_endpoints(client: AsyncClient):
    h = await client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    m = await client.get("/api/v1/metrics")
    assert m.status_code == 200
    data = m.json()
    assert "total_calls" in data
    assert "p95_latency_ms" in data


@pytest.mark.asyncio
async def test_full_call_audit_export_and_review_flow(client: AsyncClient):
    payload = {
        "call_id": "INT-CALL-001",
        "agent_id": "agent-int-1",
        "customer_id": "CUST-SECRET-99",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": 95.0,
        "transcript": [
            {"speaker": "agent", "text": "You have guaranteed approval on this loan today!"},
            {"speaker": "customer", "text": "Great, thank you."},
        ],
        "metadata": {"channel": "voice"},
    }
    resp = await client.post("/api/v1/calls", json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "processed"
    audit_id = body["audit_id"]

    # Fetch audit detail
    detail = await client.get(f"/api/v1/audits/{audit_id}")
    assert detail.status_code == 200
    djson = detail.json()
    assert djson["risk_score"] >= 80
    assert len(djson["violations"]) >= 1
    assert len(djson["invariant_results"]) >= 8

    # Export CSV & JSON
    csv_resp = await client.get("/api/v1/audits/export?format=csv")
    assert csv_resp.status_code == 200
    assert "INT-CALL-001" in csv_resp.text

    json_resp = await client.get("/api/v1/audits/export?format=json")
    assert json_resp.status_code == 200
    assert json_resp.json()["count"] >= 1

    # Check alert created & submit review
    alerts_resp = await client.get("/api/v1/alerts")
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()["items"]
    assert len(alerts) >= 1

    rev_resp = await client.post(
        "/api/v1/reviews",
        json={
            "alert_id": alerts[0]["id"],
            "reviewer_id": "qa-lead",
            "new_status": "confirmed_violation",
            "notes": "Confirmed critical guarantee violation.",
        },
    )
    assert rev_resp.status_code == 201
    assert rev_resp.json()["new_status"] == "confirmed_violation"


@pytest.mark.asyncio
async def test_policy_crud_and_versioning(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/policies",
        json={
            "id": "POL-CUSTOM-01",
            "name": "Custom Fee Transparency",
            "description": "Agent must not promise zero-cost forever.",
            "category": "misleading_claims",
            "severity": "medium",
            "detection_method": "deterministic",
            "is_enabled": True,
            "is_critical_invariant": False,
            "threshold": 0.5,
            "rules_config": {
                "rule_type": "pattern",
                "speaker_scope": "agent",
                "patterns": [r"\bfree\s+forever\b"],
            },
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["current_version"] == 1

    update_resp = await client.put(
        "/api/v1/policies/POL-CUSTOM-01",
        json={"severity": "high", "is_enabled": False},
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["current_version"] == 2
    assert updated["severity"] == "high"
    assert updated["is_enabled"] is False
    assert len(updated["versions"]) == 2


@pytest.mark.asyncio
async def test_jsonl_ingestion_endpoint(client: AsyncClient):
    lines = [
        json.dumps(
            {
                "call_id": "JSONL-1",
                "agent_id": "agent-j1",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "transcript": [{"speaker": "agent", "text": "Hello, this call is recorded."}],
            }
        ),
        "{broken json line",
    ]
    resp = await client.post("/api/v1/calls/jsonl", content="\n".join(lines))
    assert resp.status_code == 201
    data = resp.json()
    assert data["total_received"] == 2
    assert data["processed"] == 1
    assert data["rejected"] == 1
