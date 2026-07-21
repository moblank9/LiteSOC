from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.event import SecurityEvent, EventSeverity, EventSource


class EventService:
    @staticmethod
    async def create_event(
        db: AsyncSession,
        hostname: str,
        source: EventSource,
        severity: EventSeverity,
        event_type: Optional[str] = None,
        description: Optional[str] = None,
        user_name: Optional[str] = None,
        source_ip: Optional[str] = None,
        destination_ip: Optional[str] = None,
        event_id: Optional[str] = None,
        raw_log: Optional[str] = None,
        metadata: Optional[dict] = None,
        asset_id: Optional[UUID] = None,
    ) -> SecurityEvent:
        event = SecurityEvent(
            hostname=hostname,
            source=source,
            severity=severity,
            event_type=event_type,
            description=description,
            user_name=user_name,
            source_ip=source_ip,
            destination_ip=destination_ip,
            event_id=event_id,
            raw_log=raw_log,
            metadata=metadata,
            asset_id=asset_id,
        )
        db.add(event)
        await db.flush()
        await db.refresh(event)
        return event

    @staticmethod
    async def get_by_id(db: AsyncSession, event_id: UUID) -> Optional[SecurityEvent]:
        result = await db.execute(select(SecurityEvent).where(SecurityEvent.id == event_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def search_events(
        db: AsyncSession,
        hostname: Optional[str] = None,
        source: Optional[EventSource] = None,
        severity: Optional[EventSeverity] = None,
        event_type: Optional[str] = None,
        user_name: Optional[str] = None,
        source_ip: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        keyword: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[SecurityEvent], int]:
        filters = []
        if hostname:
            filters.append(SecurityEvent.hostname.ilike(f"%{hostname}%"))
        if source:
            filters.append(SecurityEvent.source == source)
        if severity:
            filters.append(SecurityEvent.severity == severity)
        if event_type:
            filters.append(SecurityEvent.event_type.ilike(f"%{event_type}%"))
        if user_name:
            filters.append(SecurityEvent.user_name.ilike(f"%{user_name}%"))
        if source_ip:
            filters.append(SecurityEvent.source_ip == source_ip)
        if date_from:
            filters.append(SecurityEvent.timestamp >= date_from)
        if date_to:
            filters.append(SecurityEvent.timestamp <= date_to)
        if keyword:
            keyword_filter = SecurityEvent.description.ilike(f"%{keyword}%")
            filters.append(keyword_filter)

        query = select(SecurityEvent)
        count_query = select(func.count()).select_from(SecurityEvent)

        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        query = query.order_by(SecurityEvent.timestamp.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def bulk_create_events(
        db: AsyncSession, events_data: list[dict]
    ) -> list[SecurityEvent]:
        events = []
        for data in events_data:
            event = SecurityEvent(**data)
            db.add(event)
            events.append(event)
        await db.flush()
        for event in events:
            await db.refresh(event)
        return events

    @staticmethod
    async def get_stats(db: AsyncSession) -> dict:
        total_result = await db.execute(select(func.count()).select_from(SecurityEvent))
        total = total_result.scalar()

        severity_query = (
            select(SecurityEvent.severity, func.count())
            .group_by(SecurityEvent.severity)
        )
        severity_result = await db.execute(severity_query)
        severity_breakdown = {row[0].value: row[1] for row in severity_result.all()}

        source_query = (
            select(SecurityEvent.source, func.count())
            .group_by(SecurityEvent.source)
        )
        source_result = await db.execute(source_query)
        source_breakdown = {row[0].value: row[1] for row in source_result.all()}

        return {
            "total": total,
            "by_severity": severity_breakdown,
            "by_source": source_breakdown,
        }
