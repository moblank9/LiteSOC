from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.user import User
from backend.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class AlertCount(BaseModel):
    total: int
    new: int
    investigating: int


class IncidentCount(BaseModel):
    total: int
    open: int


class AssetCount(BaseModel):
    total: int
    online: int


class AgentCount(BaseModel):
    total: int
    online: int


class DashboardStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    alerts: AlertCount
    incidents: IncidentCount
    events_24h: int
    assets: AssetCount
    agents: AgentCount


class TimelinePoint(BaseModel):
    timestamp: str
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    info: int = 0


class ThreatMapEntry(BaseModel):
    ip: str
    count: int


class AgentsHealth(BaseModel):
    total: int
    online: int
    status: str


class SystemHealth(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    database: str
    agents: AgentsHealth
    api: str
    websocket: str


@router.get("/stats", response_model=DashboardStats)
async def get_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stats = await DashboardService.get_dashboard_stats(db)
    return DashboardStats(**stats)


@router.get("/alerts-timeline", response_model=list[TimelinePoint])
async def get_alerts_timeline(
    period: str = Query("24h", regex="^(24h|7d|30d)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    timeline = await DashboardService.get_alerts_timeline(db, period=period)
    return [TimelinePoint(**point) for point in timeline]


@router.get("/threat-map", response_model=list[ThreatMapEntry])
async def get_threat_map(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await DashboardService.get_threat_map(db)
    return [ThreatMapEntry(**entry) for entry in data]


@router.get("/system-health", response_model=SystemHealth)
async def get_system_health(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    health = await DashboardService.get_system_health(db)
    return SystemHealth(**health)
