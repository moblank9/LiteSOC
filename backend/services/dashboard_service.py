from datetime import datetime, timezone, timedelta

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.alert import Alert, AlertStatus, AlertSeverity
from backend.models.incident import Incident, IncidentStatus, IncidentSeverity
from backend.models.event import SecurityEvent, EventSeverity
from backend.models.asset import Asset
from backend.models.agent import Agent, AgentStatus


class DashboardService:
    @staticmethod
    async def get_dashboard_stats(db: AsyncSession) -> dict:
        now = datetime.now(timezone.utc)
        last_24h = now - timedelta(hours=24)

        alert_total = await db.execute(select(func.count()).select_from(Alert))
        alert_new = await db.execute(
            select(func.count()).select_from(Alert).where(Alert.status == AlertStatus.new)
        )
        alert_investigating = await db.execute(
            select(func.count()).select_from(Alert).where(Alert.status == AlertStatus.investigating)
        )

        incident_total = await db.execute(select(func.count()).select_from(Incident))
        incident_open = await db.execute(
            select(func.count()).select_from(Incident).where(
                Incident.status.notin_([IncidentStatus.closed])
            )
        )

        event_total_24h = await db.execute(
            select(func.count()).select_from(SecurityEvent).where(
                SecurityEvent.timestamp >= last_24h
            )
        )

        asset_total = await db.execute(select(func.count()).select_from(Asset))
        asset_online = await db.execute(
            select(func.count()).select_from(Asset).where(Asset.is_online.is_(True))
        )

        agent_online = await db.execute(
            select(func.count()).select_from(Agent).where(Agent.status == AgentStatus.online)
        )
        agent_total = await db.execute(select(func.count()).select_from(Agent))

        return {
            "alerts": {
                "total": alert_total.scalar(),
                "new": alert_new.scalar(),
                "investigating": alert_investigating.scalar(),
            },
            "incidents": {
                "total": incident_total.scalar(),
                "open": incident_open.scalar(),
            },
            "events_24h": event_total_24h.scalar(),
            "assets": {
                "total": asset_total.scalar(),
                "online": asset_online.scalar(),
            },
            "agents": {
                "total": agent_total.scalar(),
                "online": agent_online.scalar(),
            },
        }

    @staticmethod
    async def get_alerts_timeline(
        db: AsyncSession, period: str = "24h"
    ) -> list[dict]:
        now = datetime.now(timezone.utc)
        if period == "7d":
            start = now - timedelta(days=7)
            interval_hours = 24
        elif period == "30d":
            start = now - timedelta(days=30)
            interval_hours = 24
        else:
            start = now - timedelta(hours=24)
            interval_hours = 1

        query = (
            select(Alert.severity, Alert.timestamp)
            .where(Alert.timestamp >= start)
            .order_by(Alert.timestamp.asc())
        )
        result = await db.execute(query)
        rows = result.all()

        buckets: dict[str, dict[str, int]] = {}
        for severity, ts in rows:
            if interval_hours >= 24:
                key = ts.strftime("%Y-%m-%d")
            else:
                key = ts.strftime("%Y-%m-%d %H:00")
            if key not in buckets:
                buckets[key] = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
            buckets[key][severity.value] += 1

        timeline = [{"timestamp": k, **v} for k, v in sorted(buckets.items())]
        return timeline

    @staticmethod
    async def get_threat_map(db: AsyncSession) -> list[dict]:
        query = (
            select(SecurityEvent.source_ip, func.count())
            .where(SecurityEvent.source_ip.isnot(None))
            .group_by(SecurityEvent.source_ip)
            .order_by(func.count().desc())
            .limit(100)
        )
        result = await db.execute(query)
        return [{"ip": str(row[0]), "count": row[1]} for row in result.all()]

    @staticmethod
    async def get_system_health(db: AsyncSession) -> dict:
        agent_total = await db.execute(select(func.count()).select_from(Agent))
        agent_online = await db.execute(
            select(func.count()).select_from(Agent).where(Agent.status == AgentStatus.online)
        )
        total_agents = agent_total.scalar()
        online_agents = agent_online.scalar()

        db_healthy = True
        try:
            await db.execute(select(func.count()).select_from(Alert))
        except Exception:
            db_healthy = False

        return {
            "database": "healthy" if db_healthy else "unhealthy",
            "agents": {
                "total": total_agents,
                "online": online_agents,
                "status": "healthy" if online_agents > 0 else "degraded",
            },
            "api": "healthy",
            "websocket": "healthy",
        }
