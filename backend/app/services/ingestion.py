import json
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.engines.ai_auditor import AIContextualAuditor
from app.engines.validation import TranscriptValidationError, validate_and_normalize_call
from app.models.domain import Call
from app.repositories.audit_repo import AuditRepository
from app.schemas.api import (
    BatchCallIngestResponse,
    CallIngestRequest,
    CallIngestResponse,
)
from app.services.alert_service import AlertService
from app.services.metrics_service import runtime_metrics
from app.services.pipeline import AuditPipeline
from app.services.policy_service import PolicyService

logger = get_logger(__name__)


class CallIngestionService:
    def __init__(
        self,
        db: AsyncSession,
        ai_auditor: AIContextualAuditor | None = None,
    ):
        self.db = db
        self.repo = AuditRepository(db)
        self.policy_service = PolicyService(db)
        self.pipeline = AuditPipeline(db, ai_auditor=ai_auditor)
        self.alert_service = AlertService(db)

    async def ingest_single(self, payload: CallIngestRequest) -> CallIngestResponse:
        # 1. Validate & normalize transcript (Invariant 8)
        try:
            norm = validate_and_normalize_call(payload)
        except TranscriptValidationError as exc:
            runtime_metrics.record_failure()
            return CallIngestResponse(
                call_id=payload.call_id,
                status="rejected",
                message=str(exc),
            )

        # 2. Idempotent duplicate check (Invariant 2)
        existing = await self.repo.get_call_by_call_id(norm.call_id)
        if existing is not None:
            return CallIngestResponse(
                call_id=norm.call_id,
                status="duplicate",
                audit_id=existing.audit.id if existing.audit else None,
                risk_score=existing.audit.risk_score if existing.audit else None,
                risk_level=existing.audit.risk_level if existing.audit else None,
                overall_status=existing.audit.overall_status if existing.audit else None,
                message="Duplicate call_id detected; returning existing audit record.",
            )

        # 3. Load active policies snapshot
        policies = await self.policy_service.list_policies(enabled_only=True)

        # 4. Persist Call + Audit inside a transaction; handle concurrent duplicate race via IntegrityError
        try:
            await self.repo.ensure_agent(norm.agent_id)
            call_row = Call(
                call_id=norm.call_id,
                agent_id=norm.agent_id,
                customer_anon_id=norm.customer_anon_id,
                call_timestamp=norm.call_timestamp,
                duration_seconds=norm.duration_seconds,
                transcript=norm.transcript,
                transcript_hash=norm.transcript_hash,
                call_metadata=norm.metadata,
            )
            self.db.add(call_row)
            await self.db.flush()

            audit = await self.pipeline.process(norm, policies)
            await self.db.commit()

            runtime_metrics.record_audit(
                latency_ms=audit.processing_duration_ms,
                ai_fallback=audit.ai_fallback_triggered,
            )

            return CallIngestResponse(
                call_id=norm.call_id,
                status="processed",
                audit_id=audit.id,
                risk_score=audit.risk_score,
                risk_level=audit.risk_level,
                overall_status=audit.overall_status,
                message="Call ingested and audited successfully.",
            )
        except IntegrityError:
            await self.db.rollback()
            existing = await self.repo.get_call_by_call_id(norm.call_id)
            return CallIngestResponse(
                call_id=norm.call_id,
                status="duplicate",
                audit_id=existing.audit.id if existing and existing.audit else None,
                risk_score=existing.audit.risk_score if existing and existing.audit else None,
                risk_level=existing.audit.risk_level if existing and existing.audit else None,
                overall_status=existing.audit.overall_status if existing and existing.audit else None,
                message="Concurrent duplicate call_id detected; existing audit preserved.",
            )
        except Exception as exc:
            await self.db.rollback()
            runtime_metrics.record_failure()
            logger.exception(
                "Unexpected error auditing call",
                extra={"extra_fields": {"call_id": norm.call_id}},
            )
            try:
                await self.alert_service.create_processing_failure_alert(
                    norm.call_id, f"Pipeline error: {type(exc).__name__}"
                )
            except Exception:
                pass
            raise

    async def ingest_batch(self, calls: list[CallIngestRequest]) -> BatchCallIngestResponse:
        results: list[CallIngestResponse] = []
        processed = 0
        duplicates = 0
        rejected = 0

        for item in calls:
            res = await self.ingest_single(item)
            results.append(res)
            if res.status == "processed":
                processed += 1
            elif res.status == "duplicate":
                duplicates += 1
            else:
                rejected += 1

        return BatchCallIngestResponse(
            total_received=len(calls),
            processed=processed,
            duplicates=duplicates,
            rejected=rejected,
            results=results,
        )

    async def ingest_jsonl(self, raw_text: str) -> BatchCallIngestResponse:
        results: list[CallIngestResponse] = []
        processed = 0
        duplicates = 0
        rejected = 0

        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        for idx, line in enumerate(lines):
            try:
                data = json.loads(line)
                req = CallIngestRequest.model_validate(data)
            except Exception as exc:
                rejected += 1
                runtime_metrics.record_failure()
                results.append(
                    CallIngestResponse(
                        call_id=f"line_{idx + 1}",
                        status="rejected",
                        message=f"Malformed JSONL record at line {idx + 1}: {exc}",
                    )
                )
                continue

            res = await self.ingest_single(req)
            results.append(res)
            if res.status == "processed":
                processed += 1
            elif res.status == "duplicate":
                duplicates += 1
            else:
                rejected += 1

        return BatchCallIngestResponse(
            total_received=len(lines),
            processed=processed,
            duplicates=duplicates,
            rejected=rejected,
            results=results,
        )
