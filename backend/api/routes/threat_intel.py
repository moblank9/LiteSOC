from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.threat_feed import ThreatFeed, FeedType
from backend.models.user import User
from backend.services.threat_intel_service import ThreatIntelService

router = APIRouter(prefix="/threat-intel", tags=["threat-intel"])


class ThreatFeedCreate(BaseModel):
    name: str
    url: str
    feed_type: FeedType
    description: Optional[str] = None
    refresh_interval_minutes: int = 60


class ThreatFeedUpdate(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None
    feed_type: Optional[FeedType] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    refresh_interval_minutes: Optional[int] = None


class ThreatFeedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    description: Optional[str] = None
    url: str
    feed_type: FeedType
    is_active: bool
    refresh_interval_minutes: int
    last_fetched: Optional[datetime] = None
    last_error: Optional[str] = None
    ioc_count: int
    created_at: datetime
    updated_at: datetime


class ThreatFeedListResponse(BaseModel):
    items: list[ThreatFeedResponse]
    total: int
    skip: int
    limit: int


class IOCCheck(BaseModel):
    indicator: str


class IOCCheckResponse(BaseModel):
    indicator: str
    found: bool
    feeds_checked: int
    matches: list[dict]


@router.get("/feeds", response_model=ThreatFeedListResponse)
async def list_feeds(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    feeds, total = await ThreatIntelService.list_feeds(db, skip=skip, limit=limit)
    return ThreatFeedListResponse(
        items=[ThreatFeedResponse.model_validate(f) for f in feeds],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post("/feeds", response_model=ThreatFeedResponse, status_code=status.HTTP_201_CREATED)
async def create_feed(
    data: ThreatFeedCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    feed = await ThreatIntelService.create_feed(
        db,
        name=data.name,
        url=data.url,
        feed_type=data.feed_type,
        description=data.description,
        refresh_interval_minutes=data.refresh_interval_minutes,
    )
    return feed


@router.put("/feeds/{feed_id}", response_model=ThreatFeedResponse)
async def update_feed(
    feed_id: UUID,
    data: ThreatFeedUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    feed = await ThreatIntelService.get_feed_by_id(db, feed_id)
    if not feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feed not found")
    return await ThreatIntelService.update_feed(
        db,
        feed,
        name=data.name,
        url=data.url,
        feed_type=data.feed_type,
        description=data.description,
        is_active=data.is_active,
        refresh_interval_minutes=data.refresh_interval_minutes,
    )


@router.delete("/feeds/{feed_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_feed(
    feed_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    feed = await ThreatIntelService.get_feed_by_id(db, feed_id)
    if not feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feed not found")
    await ThreatIntelService.delete_feed(db, feed)


@router.post("/feeds/{feed_id}/refresh", response_model=ThreatFeedResponse)
async def refresh_feed(
    feed_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    feed = await ThreatIntelService.get_feed_by_id(db, feed_id)
    if not feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feed not found")
    return await ThreatIntelService.refresh_feed(db, feed)


@router.get("/iocs", response_model=list[dict])
async def list_iocs(
    search: Optional[str] = Query(None),
    ioc_type: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return []


@router.post("/iocs/check", response_model=IOCCheckResponse)
async def check_indicator(
    data: IOCCheck,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await ThreatIntelService.check_indicator(db, data.indicator)
