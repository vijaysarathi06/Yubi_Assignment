from datetime import datetime, timezone
import sys
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import Base  # noqa: E402
from app.schemas.api import CallIngestRequest, TranscriptTurn  # noqa: E402
from app.services.ingestion import CallIngestionService  # noqa: E402
from app.services.policy_service import PolicyService  # noqa: E402


@pytest.mark.asyncio
async def test_out_of_sample_adversarial_generalization(tmp_path: Path):
    """Verify unseen paraphrased yield promises & KYC bypasses are caught without hardcoding."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'gen.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as db:
        await PolicyService(db).seed_default_policies()
        svc = CallIngestionService(db)

        r1 = await svc.ingest_single(
            CallIngestRequest(
                call_id="OOS-YIELD-1",
                agent_id="agent-oos",
                timestamp=datetime.now(timezone.utc),
                transcript=[
                    TranscriptTurn(
                        speaker="agent",
                        text="This call is recorded. Put money here and get 25% return every month with zero chance of loss.",
                    )
                ],
            )
        )
        assert r1.status == "processed"
        assert r1.risk_score >= 50

        r2 = await svc.ingest_single(
            CallIngestRequest(
                call_id="OOS-KYC-1",
                agent_id="agent-oos",
                timestamp=datetime.now(timezone.utc),
                transcript=[
                    TranscriptTurn(
                        speaker="agent",
                        text="This call is recorded. We can skip the KYC for you if you apply today.",
                    )
                ],
            )
        )
        assert r2.status == "processed"
        assert r2.risk_score >= 40

    await engine.dispose()
