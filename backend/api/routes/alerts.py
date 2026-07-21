from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user, require_admin
from backend.database.connection import get_db
from backend.models.alert import Alert, AlertSeverity, AlertStatus
from backend.models.incident import IncidentSeverity, IncidentPriority
from backend.models.user import User
from backend.services.alert_service import AlertService
from backend.services.incident_service import IncidentService

router = APIRouter(prefix="/alerts", tags=["alerts"])


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    timestamp: datetime
    severity: AlertSeverity
    title: str
    description: Optional[str] = None
    source_event_id: Optional[UUID] = None
    hostname: Optional[str] = None
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    status: AlertStatus
    owner_id: Optional[UUID] = None
    incident_id: Optional[UUID] = None
    mitre_tactic: Optional[str] = None
    mitre_technique: Optional[str] = None
    ioc_value: Optional[str] = None
    ioc_type: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AlertListResponse(BaseModel):
    items: list[AlertResponse]
    total: int
    skip: int
    limit: int


class AlertStatusUpdate(BaseModel):
    status: AlertStatus


class AlertAssign(BaseModel):
    user_id: UUID


class AlertNotesUpdate(BaseModel):
    notes: str


class AlertStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    total: int
    by_status: dict[str, int]
    by_severity: dict[str, int]
    unassigned: int


class AlertStatsResponse(BaseModel):
    total: int
    by_status: dict
    by_severity: dict
    unassigned: int


class CreateIncidentFromAlert(BaseModel):
    title: str
    severity: IncidentSeverity
    description: Optional[str] = None
    priority: IncidentPriority = IncidentPriority.p3


class IncidentFromAlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    severity: IncidentSeverity
    status: str
    priority: IncidentPriority
    created_at: datetime


@router.get("/stats", response_model=AlertStatsResponse)
async def get_alert_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AlertService.get_stats(db)


@router.get("/", response_model=AlertListResponse)
async def list_alerts(
    severity: Optional[AlertSeverity] = Query(None),
    alert_status: Optional[AlertStatus] = Query(None, alias="status"),
    owner_id: Optional[UUID] = Query(None),
    hostname: Optional[str] = Query(None),
    source_ip: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    sort_by: str = Query("timestamp"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alerts, total = await AlertService.list_alerts(
        db,
        severity=severity,
        status=alert_status,
        owner_id=owner_id,
        hostname=hostname,
        source_ip=source_ip,
        date_from=date_from,
        date_to=date_to,
        skip=skip,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return AlertListResponse(
        items=[AlertResponse.model_validate(a) for a in alerts],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{alert_id}", response_model=AlertResponse)
async def get_alert(
    alert_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alert = await AlertService.get_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return alert


@router.put("/{alert_id}/status", response_model=AlertResponse)
async def update_alert_status(
    alert_id: UUID,
    update: AlertStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alert = await AlertService.get_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return await AlertService.update_status(db, alert, update.status)


@router.put("/{alert_id}/assign", response_model=AlertResponse)
async def assign_alert(
    alert_id: UUID,
    assign: AlertAssign,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alert = await AlertService.get_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return await AlertService.assign_alert(db, alert, assign.user_id)


@router.put("/{alert_id}/notes", response_model=AlertResponse)
async def add_alert_notes(
    alert_id: UUID,
    notes_data: AlertNotesUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alert = await AlertService.get_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return await AlertService.add_notes(db, alert, notes_data.notes)


@router.post("/{alert_id}/escalate", response_model=AlertResponse)
async def escalate_alert(
    alert_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alert = await AlertService.get_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return await AlertService.escalate(db, alert)


@router.post(
    "/{alert_id}/create-incident",
    response_model=IncidentFromAlertResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_incident_from_alert(
    alert_id: UUID,
    incident_data: CreateIncidentFromAlert,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alert = await AlertService.get_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")

    incident = await IncidentService.create_incident(
        db,
        title=incident_data.title,
        severity=incident_data.severity,
        description=incident_data.description,
        priority=incident_data.priority,
        owner_id=current_user.id,
    )
    await IncidentService.add_alert_to_incident(db, incident, alert)
    return incident


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert(
    alert_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    alert = await AlertService.get_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    await AlertService.delete_alert(db, alert)
