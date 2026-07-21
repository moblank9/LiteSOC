from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.agent import Agent, AgentStatus, AgentPlatform


class AgentService:
    @staticmethod
    async def get_by_id(db: AsyncSession, agent_id: UUID) -> Optional[Agent]:
        result = await db.execute(select(Agent).where(Agent.id == agent_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_agents(
        db: AsyncSession,
        status: Optional[AgentStatus] = None,
        platform: Optional[AgentPlatform] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Agent], int]:
        query = select(Agent)
        count_query = select(func.count()).select_from(Agent)
        if status:
            query = query.where(Agent.status == status)
            count_query = count_query.where(Agent.status == status)
        if platform:
            query = query.where(Agent.platform == platform)
            count_query = count_query.where(Agent.platform == platform)

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        query = query.order_by(Agent.installed_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def register_agent(
        db: AsyncSession,
        asset_id: UUID,
        agent_version: str,
        platform: AgentPlatform,
        config: Optional[dict] = None,
    ) -> Agent:
        agent = Agent(
            asset_id=asset_id,
            agent_version=agent_version,
            platform=platform,
            status=AgentStatus.online,
            config=config or {},
            last_heartbeat=datetime.now(timezone.utc),
        )
        db.add(agent)
        await db.flush()
        await db.refresh(agent)
        return agent

    @staticmethod
    async def heartbeat(
        db: AsyncSession,
        agent: Agent,
        cpu_usage: Optional[float] = None,
        ram_usage: Optional[float] = None,
        disk_usage: Optional[float] = None,
        agent_version: Optional[str] = None,
    ) -> Agent:
        now = datetime.now(timezone.utc)
        agent.last_heartbeat = now
        agent.status = AgentStatus.online
        if cpu_usage is not None:
            agent.cpu_usage = cpu_usage
        if ram_usage is not None:
            agent.ram_usage = ram_usage
        if disk_usage is not None:
            agent.disk_usage = disk_usage
        if agent_version is not None:
            agent.agent_version = agent_version
        await db.flush()
        await db.refresh(agent)
        return agent

    @staticmethod
    async def update_config(
        db: AsyncSession, agent: Agent, config: dict
    ) -> Agent:
        agent.config = config
        await db.flush()
        await db.refresh(agent)
        return agent

    @staticmethod
    async def delete_agent(db: AsyncSession, agent: Agent) -> None:
        await db.delete(agent)
        await db.flush()

    @staticmethod
    async def get_stats(db: AsyncSession) -> dict:
        total_result = await db.execute(select(func.count()).select_from(Agent))
        total = total_result.scalar()

        online_result = await db.execute(
            select(func.count()).select_from(Agent).where(Agent.status == AgentStatus.online)
        )
        online = online_result.scalar()

        offline_result = await db.execute(
            select(func.count()).select_from(Agent).where(Agent.status == AgentStatus.offline)
        )
        offline = offline_result.scalar()

        error_result = await db.execute(
            select(func.count()).select_from(Agent).where(Agent.status == AgentStatus.error)
        )
        error = error_result.scalar()

        return {
            "total": total,
            "online": online,
            "offline": offline,
            "error": error,
        }
