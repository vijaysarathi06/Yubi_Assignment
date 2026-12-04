from datetime import datetime
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.domain import Agent, Audit, Call, InvariantResult, Violation


class AuditRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_call_by_call_id(self, call_id: str) -> Call | None:
        stmt = (
            select(Call)
            .options(selectinload(Call.audit))
            .where(Call.call_id == call_id)
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def ensure_agent(self, agent_id: str) -> Agent:
        res = await self.db.execute(select(Agent).where(Agent.id == agent_id))
        agent = res.scalar_one_or_none()
        if agent is None:
            agent = Agent(id=agent_id, name=f"Voice Agent {agent_id}")
            self.db.add(agent)
            await self.db.flush()
        return agent

    async def list_calls(
        self,
        search: str | None = None,
        agent_id: str | None = None,
        risk_level: str | None = None,
        status: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[tuple[Call, Audit | None]], int]:
        stmt = select(Call, Audit).outerjoin(Audit, Call.call_id == Audit.call_id)
        count_stmt = select(func.count(Call.id)).outerjoin(Audit, Call.call_id == Audit.call_id)

        filters = []
        if search:
            like = f"%{search}%"
            filters.append(Call.call_id.ilike(like) | Call.agent_id.ilike(like))
        if agent_id:
            filters.append(Call.agent_id == agent_id)
        if risk_level:
            filters.append(Audit.risk_level == risk_level)
        if status:
            filters.append(Audit.overall_status == status)
        if start_date:
            filters.append(Call.call_timestamp >= start_date)
        if end_date:
            filters.append(Call.call_timestamp <= end_date)

        for f in filters:
            stmt = stmt.where(f)
            count_stmt = count_stmt.where(f)

        total = (await self.db.execute(count_stmt)).scalar_one()
        stmt = stmt.order_by(Call.ingested_at.desc()).limit(limit).offset(offset)
        rows = (await self.db.execute(stmt)).all()
        return [(r[0], r[1]) for r in rows], total

    async def list_audits(
        self,
        agent_id: str | None = None,
        risk_level: str | None = None,
        status: str | None = None,
        min_risk: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Audit], int]:
        stmt = select(Audit).options(selectinload(Audit.violations))
        count_stmt = select(func.count(Audit.id))

        if agent_id:
            stmt = stmt.where(Audit.agent_id == agent_id)
            count_stmt = count_stmt.where(Audit.agent_id == agent_id)
        if risk_level:
            stmt = stmt.where(Audit.risk_level == risk_level)
            count_stmt = count_stmt.where(Audit.risk_level == risk_level)
        if status:
            stmt = stmt.where(Audit.overall_status == status)
            count_stmt = count_stmt.where(Audit.overall_status == status)
        if min_risk is not None:
            stmt = stmt.where(Audit.risk_score >= min_risk)
            count_stmt = count_stmt.where(Audit.risk_score >= min_risk)

        total = (await self.db.execute(count_stmt)).scalar_one()
        stmt = stmt.order_by(Audit.created_at.desc()).limit(limit).offset(offset)
        audits = (await self.db.execute(stmt)).scalars().all()
        return list(audits), total

    async def get_audit_detail(self, audit_id: str) -> Audit | None:
        stmt = (
            select(Audit)
            .options(
                selectinload(Audit.call),
                selectinload(Audit.violations),
                selectinload(Audit.invariant_results),
            )
            .where((Audit.id == audit_id) | (Audit.call_id == audit_id))
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()
