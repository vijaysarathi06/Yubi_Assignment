from pathlib import Path
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.domain import Call
from app.services.ingestion import CallIngestionService
from app.services.policy_service import PolicyService

logger = get_logger(__name__)


def _find_sample_dataset() -> Path | None:
    candidates = [
        Path("/app/datasets/sample_calls.jsonl"),
        Path(__file__).resolve().parents[3] / "datasets" / "sample_calls.jsonl",
        Path("datasets/sample_calls.jsonl"),
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


async def seed_initial_data(db: AsyncSession, ingest_sample_calls: bool = True) -> None:
    policy_svc = PolicyService(db)
    created_policies = await policy_svc.seed_default_policies()
    if created_policies:
        logger.info("Seeded default policies", extra={"extra_fields": {"count": created_policies}})

    if not ingest_sample_calls:
        return

    existing_calls = (await db.execute(select(func.count(Call.id)))).scalar_one()
    if existing_calls > 0:
        return

    dataset_path = _find_sample_dataset()
    if dataset_path is None:
        logger.warning("Sample dataset not found; skipping initial call seeding.")
        return

    raw_jsonl = dataset_path.read_text(encoding="utf-8")
    ingestion_svc = CallIngestionService(db)
    res = await ingestion_svc.ingest_jsonl(raw_jsonl)
    logger.info(
        "Seeded sample dataset",
        extra={
            "extra_fields": {
                "total": res.total_received,
                "processed": res.processed,
                "duplicates": res.duplicates,
                "rejected": res.rejected,
            }
        },
    )
