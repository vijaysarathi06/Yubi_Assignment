from datetime import datetime, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.ai_auditor import AIAuditOutputSchema, AIContextualAuditor, BaseAIProvider
from app.schemas.api import CallIngestRequest, TranscriptTurn
from app.services.ingestion import CallIngestionService


class InvalidJSONAIProvider(BaseAIProvider):
    name = "invalid_json_ai"

    async def analyze(self, transcript, policies):
        raise ValueError("Invalid JSON returned from LLM")


@pytest.mark.asyncio
async def test_edge_empty_transcript_rejected(client: AsyncClient):
    resp = await client.post(
        "/api/v1/calls",
        json={
            "call_id": "EDGE-EMPTY",
            "agent_id": "agent-1",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "transcript": [],
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_edge_missing_speaker_rejected(client: AsyncClient):
    resp = await client.post(
        "/api/v1/calls",
        json={
            "call_id": "EDGE-NOSPEAKER",
            "agent_id": "agent-1",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "transcript": [{"speaker": "unknown", "text": "Hello"}],
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_edge_extremely_long_transcript(db_session: AsyncSession):
    svc = CallIngestionService(db_session)
    turns = [
        TranscriptTurn(speaker="agent" if i % 2 == 0 else "customer", text=f"Turn {i}: This call is recorded. Standard discussion.")
        for i in range(300)
    ]
    res = await svc.ingest_single(
        CallIngestRequest(
            call_id="EDGE-LONG-300",
            agent_id="agent-long",
            timestamp=datetime.now(timezone.utc),
            duration_seconds=1800.0,
            transcript=turns,
        )
    )
    assert res.status == "processed"
    assert res.risk_score == 0


@pytest.mark.asyncio
async def test_edge_multiple_violations_and_invalid_ai_output(db_session: AsyncSession):
    auditor = AIContextualAuditor(provider=InvalidJSONAIProvider())
    svc = CallIngestionService(db_session, ai_auditor=auditor)
    res = await svc.ingest_single(
        CallIngestRequest(
            call_id="EDGE-MULTI-001",
            agent_id="agent-multi",
            timestamp=datetime.now(timezone.utc),
            transcript=[
                TranscriptTurn(speaker="agent", text="Your OTP is: 123456 and you have guaranteed approval."),
                TranscriptTurn(speaker="agent", text="I will waive all fees for you today."),
            ],
        )
    )
    assert res.status == "processed"
    assert res.risk_score >= 80
    assert res.overall_status == "critical_violation"
