from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.alert import AlertResponse
from backend.models.incident import (
    Incident,
    IncidentSeverity,
    IncidentStatus,
    IncidentPriority,
)
from backend.models.user import User
from backend.services.incident_service import IncidentService

router = APIRouter(prefix="/incidents", tags=["incidents"])


class IncidentCreate(BaseModel):
    title: str
    description: Optional[str] = None
    severity: IncidentSeverity
    priority: IncidentPriority = IncidentPriority.p3
    owner_id: Optional[UUID] = None
    evidence: Optional[dict] = None


class IncidentUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    severity: Optional[IncidentSeverity] = None
    priority: Optional[IncidentPriority] = None
    evidence: Optional[dict] = None


class IncidentStatusUpdate(BaseModel):
    status: IncidentStatus


class IncidentAssign(BaseModel):
    user_id: UUID


class IncidentClose(BaseModel):
    resolution_notes: str


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    description: Optional[str] = None
    severity: IncidentSeverity
    status: IncidentStatus
    priority: IncidentPriority
    owner_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    closed_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    evidence: Optional[dict] = None
    timeline: Optional[list] = None


class IncidentListResponse(BaseModel):
    items: list[IncidentResponse]
    total: int
    skip: int
    limit: int


class IncidentStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    total: int
    open: int
    by_status: dict[str, int]
    by_severity: dict[str, int]
    by_priority: dict[str, int]


class TimelineEntry(BaseModel):
    timestamp: str
    action: str
    details: str


@router.get("/stats", response_model=IncidentStats)
async def get_incident_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await IncidentService.get_stats(db)


@router.get("/", response_model=IncidentListResponse)
async def list_incidents(
    severity: Optional[IncidentSeverity] = Query(None),
    incident_status: Optional[IncidentStatus] = Query(None, alias="status"),
    priority: Optional[IncidentPriority] = Query(None),
    owner_id: Optional[UUID] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incidents, total = await IncidentService.list_incidents(
        db,
        severity=severity,
        status=incident_status,
        priority=priority,
        owner_id=owner_id,
        skip=skip,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return IncidentListResponse(
        items=[IncidentResponse.model_validate(i) for i in incidents],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{incident_id}", response_model=IncidentResponse)
async def get_incident(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentService.get_by_id(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return incident


@router.post("/", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
async def create_incident(
    data: IncidentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentService.create_incident(
        db,
        title=data.title,
        severity=data.severity,
        description=data.description,
        priority=data.priority,
        owner_id=data.owner_id or current_user.id,
        evidence=data.evidence,
    )
    return incident


@router.put("/{incident_id}", response_model=IncidentResponse)
async def update_incident(
    incident_id: UUID,
    data: IncidentUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentService.get_by_id(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return await IncidentService.update_incident(
        db,
        incident,
        title=data.title,
        description=data.description,
        severity=data.severity,
        priority=data.priority,
        evidence=data.evidence,
    )


@router.put("/{incident_id}/status", response_model=IncidentResponse)
async def update_incident_status(
    incident_id: UUID,
    data: IncidentStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentService.get_by_id(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return await IncidentService.update_status(db, incident, data.status)


@router.put("/{incident_id}/assign", response_model=IncidentResponse)
async def assign_incident(
    incident_id: UUID,
    data: IncidentAssign,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentService.get_by_id(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return await IncidentService.assign_owner(db, incident, data.user_id)


@router.post("/{incident_id}/close", response_model=IncidentResponse)
async def close_incident(
    incident_id: UUID,
    data: IncidentClose,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentService.get_by_id(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return await IncidentService.close_incident(db, incident, data.resolution_notes)


@router.post("/{incident_id}/alerts/{alert_id}", response_model=IncidentResponse)
async def add_alert_to_incident(
    incident_id: UUID,
    alert_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.alert_service import AlertService

    incident = await IncidentService.get_by_id(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    alert = await AlertService.get_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return await IncidentService.add_alert_to_incident(db, incident, alert)


@router.get("/{incident_id}/timeline", response_model=list[TimelineEntry])
async def get_incident_timeline(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentService.get_by_id(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    timeline = await IncidentService.get_timeline(db, incident)
    return [TimelineEntry(**entry) for entry in timeline]
