from datetime import datetime, timezone, timedelta
import asyncio

from backend.tasks.celery_app import celery_app
from backend.database.connection import async_session_factory
from backend.models.event import SecurityEvent
from backend.models.agent import Agent, AgentStatus
from backend.models.asset import Asset
from backend.models.threat_feed import ThreatFeed
from backend.services.report_service import ReportService


def _run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="backend.tasks.scheduled.cleanup_old_events")
def cleanup_old_events():
    async def _cleanup():
        cutoff = datetime.now(timezone.utc) - timedelta(days=90)
        async with async_session_factory() as db:
            from sqlalchemy import delete
            result = await db.execute(
                delete(SecurityEvent).where(SecurityEvent.timestamp < cutoff)
            )
            await db.commit()
            return result.rowcount
    return _run_async(_cleanup())


@celery_app.task(name="backend.tasks.scheduled.refresh_threat_feeds")
def refresh_threat_feeds():
    async def _refresh():
        import aiohttp

        async with async_session_factory() as db:
            from sqlalchemy import select
            result = await db.execute(
                select(ThreatFeed).where(ThreatFeed.is_active == True)
            )
            feeds = result.scalars().all()
            refreshed_count = 0

            for feed in feeds:
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(feed.url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                            if resp.status == 200:
                                content_type = resp.headers.get("Content-Type", "")
                                if "json" in content_type:
                                    data = await resp.json()
                                else:
                                    text = await resp.text()
                                    data = [line.strip() for line in text.splitlines() if line.strip()]

                                feed.iocs = data if isinstance(data, list) else [data]
                                feed.last_fetched = datetime.now(timezone.utc)
                                refreshed_count += 1
                except Exception:
                    continue

            await db.commit()
            return refreshed_count
    return _run_async(_refresh())


@celery_app.task(name="backend.tasks.scheduled.check_agent_health")
def check_agent_health():
    async def _check():
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=5)
        async with async_session_factory() as db:
            from sqlalchemy import select, update
            result = await db.execute(
                select(Agent).where(
                    Agent.last_heartbeat < cutoff,
                    Agent.status == AgentStatus.online,
                )
            )
            stale_agents = result.scalars().all()
            count = 0
            for agent in stale_agents:
                agent.status = AgentStatus.offline
                count += 1

            if stale_agents:
                asset_ids = [agent.asset_id for agent in stale_agents]
                for asset_id in asset_ids:
                    asset_result = await db.execute(
                        select(Asset).where(Asset.id == asset_id)
                    )
                    asset = asset_result.scalar_one_or_none()
                    if asset:
                        asset.is_online = False

            await db.commit()
            return count
    return _run_async(_check())


@celery_app.task(name="backend.tasks.scheduled.generate_daily_report")
def generate_daily_report():
    async def _generate():
        from backend.models.user import User, UserRole

        async with async_session_factory() as db:
            from sqlalchemy import select
            admin_result = await db.execute(
                select(User.id)
                .where(User.role == UserRole.admin)
                .limit(1)
            )
            admin_row = admin_result.first()
            if not admin_row:
                return None
            admin_id = admin_row[0]

            service = ReportService(db)
            now = datetime.now(timezone.utc)
            yesterday = now - timedelta(days=1)
            report = await service.generate_report(
                report_type="daily",
                period_start=yesterday,
                period_end=now,
                user_id=admin_id,
            )
            await db.commit()
            return str(report.id)
    return _run_async(_generate())


@celery_app.task(name="backend.tasks.scheduled.update_asset_status")
def update_asset_status():
    async def _update():
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=10)
        async with async_session_factory() as db:
            from sqlalchemy import select, update
            result = await db.execute(
                select(Asset).where(
                    Asset.last_seen < cutoff,
                    Asset.is_online == True,
                )
            )
            stale_assets = result.scalars().all()
            count = 0
            for asset in stale_assets:
                asset.is_online = False
                count += 1
            await db.commit()
            return count
    return _run_async(_update())
