from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.event import SecurityEvent, EventSource, EventSeverity
from backend.models.user import User
from backend.services.event_service import EventService

router = APIRouter(prefix="/events", tags=["events"])


class EventCreate(BaseModel):
    hostname: str
    source: EventSource
    severity: EventSeverity
    event_type: Optional[str] = None
    description: Optional[str] = None
    user_name: Optional[str] = None
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    event_id: Optional[str] = None
    raw_log: Optional[str] = None
    metadata: Optional[dict] = None
    asset_id: Optional[UUID] = None


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    timestamp: datetime
    hostname: str
    source: EventSource
    severity: EventSeverity
    event_id: Optional[str] = None
    event_type: Optional[str] = None
    description: Optional[str] = None
    user_name: Optional[str] = None
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    raw_log: Optional[str] = None
    metadata: Optional[dict] = None
    processed: bool
    asset_id: Optional[UUID] = None


class EventListResponse(BaseModel):
    items: list[EventResponse]
    total: int
    skip: int
    limit: int


class EventBulkCreate(BaseModel):
    events: list[EventCreate]


class EventBulkResponse(BaseModel):
    created: int
    events: list[EventResponse]


class EventStatsResponse(BaseModel):
    total: int
    by_severity: dict[str, int]
    by_source: dict[str, int]


@router.get("/stats", response_model=EventStatsResponse)
async def get_event_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await EventService.get_stats(db)


@router.get("/", response_model=EventListResponse)
async def search_events(
    hostname: Optional[str] = Query(None),
    source: Optional[EventSource] = Query(None),
    severity: Optional[EventSeverity] = Query(None),
    event_type: Optional[str] = Query(None),
    user_name: Optional[str] = Query(None),
    source_ip: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    keyword: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    events, total = await EventService.search_events(
        db,
        hostname=hostname,
        source=source,
        severity=severity,
        event_type=event_type,
        user_name=user_name,
        source_ip=source_ip,
        date_from=date_from,
        date_to=date_to,
        keyword=keyword,
        skip=skip,
        limit=limit,
    )
    return EventListResponse(
        items=[EventResponse.model_validate(e) for e in events],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    event = await EventService.get_by_id(db, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    return event


@router.post("/", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def ingest_event(
    data: EventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    event = await EventService.create_event(
        db,
        hostname=data.hostname,
        source=data.source,
        severity=data.severity,
        event_type=data.event_type,
        description=data.description,
        user_name=data.user_name,
        source_ip=data.source_ip,
        destination_ip=data.destination_ip,
        event_id=data.event_id,
        raw_log=data.raw_log,
        metadata=data.metadata,
        asset_id=data.asset_id,
    )
    return event


@router.post("/bulk", response_model=EventBulkResponse, status_code=status.HTTP_201_CREATED)
async def bulk_ingest_events(
    data: EventBulkCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    events_data = []
    for event in data.events:
        events_data.append({
            "hostname": event.hostname,
            "source": event.source,
            "severity": event.severity,
            "event_type": event.event_type,
            "description": event.description,
            "user_name": event.user_name,
            "source_ip": event.source_ip,
            "destination_ip": event.destination_ip,
            "event_id": event.event_id,
            "raw_log": event.raw_log,
            "metadata": event.metadata,
            "asset_id": event.asset_id,
        })
    created_events = await EventService.bulk_create_events(db, events_data)
    return EventBulkResponse(
        created=len(created_events),
        events=[EventResponse.model_validate(e) for e in created_events],
    )
