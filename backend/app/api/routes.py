import csv
import io
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.repositories.audit_repo import AuditRepository
from app.schemas.api import (
    AlertOut,
    AuditDetailOut,
    AuditOut,
    BatchCallIngestRequest,
    BatchCallIngestResponse,
    CallIngestRequest,
    CallIngestResponse,
    CallOut,
    HealthResponse,
    HumanReviewCreate,
    HumanReviewOut,
    MetricsResponse,
    PolicyCreate,
    PolicyOut,
    PolicyUpdate,
)
from app.services.alert_service import AlertService
from app.services.ingestion import CallIngestionService
from app.services.metrics_service import MetricsService
from app.services.policy_service import PolicyService

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check(db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    db_status = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        database=db_status,
        ai_provider=settings.AI_PROVIDER,
        auditor_version=settings.AUDITOR_VERSION,
        timestamp=datetime.now(timezone.utc),
    )


@router.post(
    "/api/v1/calls",
    response_model=CallIngestResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Ingestion"],
)
async def ingest_call(
    payload: CallIngestRequest,
    db: AsyncSession = Depends(get_db),
):
    svc = CallIngestionService(db)
    result = await svc.ingest_single(payload)
    if result.status == "rejected":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=result.message)
    return result


@router.post(
    "/api/v1/calls/batch",
    response_model=BatchCallIngestResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Ingestion"],
)
async def ingest_batch(
    payload: BatchCallIngestRequest,
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    if len(payload.calls) > settings.MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Batch exceeds max size ({settings.MAX_BATCH_SIZE}).",
        )
    svc = CallIngestionService(db)
    return await svc.ingest_batch(payload.calls)


@router.post(
    "/api/v1/calls/jsonl",
    response_model=BatchCallIngestResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Ingestion"],
)
async def ingest_jsonl(
    request: Request,
    file: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
):
    if file is not None:
        raw_bytes = await file.read()
    else:
        raw_bytes = await request.body()

    settings = get_settings()
    if len(raw_bytes) > settings.MAX_REQUEST_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="JSONL payload exceeds maximum request size.",
        )

    raw_text = raw_bytes.decode("utf-8", errors="replace")
    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="Empty JSONL payload.")

    svc = CallIngestionService(db)
    return await svc.ingest_jsonl(raw_text)


@router.get("/api/v1/calls", tags=["Calls"])
async def list_calls(
    search: str | None = None,
    agent_id: str | None = None,
    risk_level: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    repo = AuditRepository(db)
    rows, total = await repo.list_calls(
        search=search,
        agent_id=agent_id,
        risk_level=risk_level,
        status=status_filter,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    items = [
        CallOut(
            id=call.id,
            call_id=call.call_id,
            agent_id=call.agent_id,
            customer_anon_id=call.customer_anon_id,
            call_timestamp=call.call_timestamp,
            duration_seconds=call.duration_seconds,
            transcript=call.transcript,
            call_metadata=call.call_metadata,
            ingested_at=call.ingested_at,
            audit_id=audit.id if audit else None,
            risk_score=audit.risk_score if audit else None,
            risk_level=audit.risk_level if audit else None,
            overall_status=audit.overall_status if audit else None,
        )
        for call, audit in rows
    ]
    return {"total": total, "limit": limit, "offset": offset, "items": items}


@router.get("/api/v1/calls/{call_id}", response_model=CallOut, tags=["Calls"])
async def get_call(call_id: str, db: AsyncSession = Depends(get_db)):
    repo = AuditRepository(db)
    call = await repo.get_call_by_call_id(call_id)
    if call is None:
        raise HTTPException(status_code=404, detail=f"Call '{call_id}' not found.")
    audit = call.audit
    return CallOut(
        id=call.id,
        call_id=call.call_id,
        agent_id=call.agent_id,
        customer_anon_id=call.customer_anon_id,
        call_timestamp=call.call_timestamp,
        duration_seconds=call.duration_seconds,
        transcript=call.transcript,
        call_metadata=call.call_metadata,
        ingested_at=call.ingested_at,
        audit_id=audit.id if audit else None,
        risk_score=audit.risk_score if audit else None,
        risk_level=audit.risk_level if audit else None,
        overall_status=audit.overall_status if audit else None,
    )


@router.get("/api/v1/audits", tags=["Audits"])
async def list_audits(
    agent_id: str | None = None,
    risk_level: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    min_risk: int | None = Query(default=None, ge=0, le=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    repo = AuditRepository(db)
    audits, total = await repo.list_audits(
        agent_id=agent_id,
        risk_level=risk_level,
        status=status_filter,
        min_risk=min_risk,
        limit=limit,
        offset=offset,
    )
    items = [
        AuditOut(
            id=a.id,
            call_id=a.call_id,
            agent_id=a.agent_id,
            overall_status=a.overall_status,
            risk_score=a.risk_score,
            risk_level=a.risk_level,
            processing_duration_ms=a.processing_duration_ms,
            policy_version_snapshot=a.policy_version_snapshot,
            auditor_version=a.auditor_version,
            ai_provider_used=a.ai_provider_used,
            ai_fallback_triggered=a.ai_fallback_triggered,
            ai_summary=a.ai_summary,
            processing_timeline=a.processing_timeline,
            created_at=a.created_at,
            violations_count=len(a.violations),
        )
        for a in audits
    ]
    return {"total": total, "limit": limit, "offset": offset, "items": items}


@router.get("/api/v1/audits/export", tags=["Audits"])
async def export_audits(
    format: str = Query(default="json", pattern="^(json|csv)$"),
    risk_level: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    repo = AuditRepository(db)
    audits, _ = await repo.list_audits(risk_level=risk_level, limit=1000, offset=0)

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "audit_id",
                "call_id",
                "agent_id",
                "overall_status",
                "risk_score",
                "risk_level",
                "violations_count",
                "processing_duration_ms",
                "ai_provider_used",
                "ai_fallback_triggered",
                "auditor_version",
                "created_at",
            ]
        )
        for a in audits:
            writer.writerow(
                [
                    a.id,
                    a.call_id,
                    a.agent_id,
                    a.overall_status,
                    a.risk_score,
                    a.risk_level,
                    len(a.violations),
                    a.processing_duration_ms,
                    a.ai_provider_used,
                    a.ai_fallback_triggered,
                    a.auditor_version,
                    a.created_at.isoformat(),
                ]
            )
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=voiceguard_audits.csv"},
        )

    payload = [
        {
            "audit_id": a.id,
            "call_id": a.call_id,
            "agent_id": a.agent_id,
            "overall_status": a.overall_status,
            "risk_score": a.risk_score,
            "risk_level": a.risk_level,
            "violations_count": len(a.violations),
            "processing_duration_ms": a.processing_duration_ms,
            "ai_provider_used": a.ai_provider_used,
            "ai_fallback_triggered": a.ai_fallback_triggered,
            "auditor_version": a.auditor_version,
            "created_at": a.created_at.isoformat(),
        }
        for a in audits
    ]
    return JSONResponse(content={"count": len(payload), "audits": payload})


@router.get("/api/v1/audits/{audit_id}", response_model=AuditDetailOut, tags=["Audits"])
async def get_audit_detail(audit_id: str, db: AsyncSession = Depends(get_db)):
    repo = AuditRepository(db)
    audit = await repo.get_audit_detail(audit_id)
    if audit is None:
        raise HTTPException(status_code=404, detail=f"Audit '{audit_id}' not found.")

    return AuditDetailOut(
        id=audit.id,
        call_id=audit.call_id,
        agent_id=audit.agent_id,
        overall_status=audit.overall_status,
        risk_score=audit.risk_score,
        risk_level=audit.risk_level,
        processing_duration_ms=audit.processing_duration_ms,
        policy_version_snapshot=audit.policy_version_snapshot,
        auditor_version=audit.auditor_version,
        ai_provider_used=audit.ai_provider_used,
        ai_fallback_triggered=audit.ai_fallback_triggered,
        ai_summary=audit.ai_summary,
        processing_timeline=audit.processing_timeline,
        created_at=audit.created_at,
        violations_count=len(audit.violations),
        transcript=audit.call.transcript if audit.call else [],
        call_timestamp=audit.call.call_timestamp if audit.call else None,
        duration_seconds=audit.call.duration_seconds if audit.call else None,
        customer_anon_id=audit.call.customer_anon_id if audit.call else None,
        violations=audit.violations,
        invariant_results=audit.invariant_results,
    )


@router.get("/api/v1/policies", response_model=list[PolicyOut], tags=["Policies"])
async def list_policies(
    enabled_only: bool = False,
    db: AsyncSession = Depends(get_db),
):
    svc = PolicyService(db)
    return await svc.list_policies(enabled_only=enabled_only)


@router.post(
    "/api/v1/policies",
    response_model=PolicyOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Policies"],
)
async def create_policy(payload: PolicyCreate, db: AsyncSession = Depends(get_db)):
    svc = PolicyService(db)
    try:
        return await svc.create_policy(payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.put("/api/v1/policies/{policy_id}", response_model=PolicyOut, tags=["Policies"])
async def update_policy(
    policy_id: str,
    payload: PolicyUpdate,
    db: AsyncSession = Depends(get_db),
):
    svc = PolicyService(db)
    updated = await svc.update_policy(policy_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found.")
    return updated


@router.get("/api/v1/alerts", tags=["Alerts"])
async def list_alerts(
    review_status: str | None = None,
    severity: str | None = None,
    alert_type: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    svc = AlertService(db)
    alerts, total = await svc.list_alerts(
        review_status=review_status,
        severity=severity,
        alert_type=alert_type,
        limit=limit,
        offset=offset,
    )
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [AlertOut.model_validate(a) for a in alerts],
    }


@router.post(
    "/api/v1/reviews",
    response_model=HumanReviewOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Alerts"],
)
async def submit_human_review(
    payload: HumanReviewCreate,
    db: AsyncSession = Depends(get_db),
):
    svc = AlertService(db)
    result = await svc.submit_review(payload)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Alert '{payload.alert_id}' not found.")
    _, review = result
    return HumanReviewOut.model_validate(review)


@router.get("/api/v1/metrics", response_model=MetricsResponse, tags=["Metrics"])
async def get_metrics(db: AsyncSession = Depends(get_db)):
    svc = MetricsService(db)
    return await svc.get_metrics()
