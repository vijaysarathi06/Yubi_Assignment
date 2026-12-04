"""CLI entrypoint for VoiceGuard offline JSONL auditing or server launch."""
import asyncio
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import AsyncSessionLocal, init_db  # noqa: E402
from app.services.ingestion import CallIngestionService  # noqa: E402
from app.services.policy_service import PolicyService  # noqa: E402


async def audit_jsonl_file(path: Path) -> dict:
    await init_db()
    async with AsyncSessionLocal() as db:
        await PolicyService(db).seed_default_policies()
        svc = CallIngestionService(db)
        res = await svc.ingest_jsonl(path.read_text(encoding="utf-8"))
        return res.model_dump()


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("datasets/sample_calls.jsonl")
    output = asyncio.run(audit_jsonl_file(target))
    print(json.dumps(output, indent=2))
