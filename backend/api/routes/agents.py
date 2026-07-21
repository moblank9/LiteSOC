from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.agent import Agent, AgentStatus, AgentPlatform
from backend.models.user import User
from backend.services.agent_service import AgentService

router = APIRouter(prefix="/agents", tags=["agents"])


class AgentRegister(BaseModel):
    asset_id: UUID
    agent_version: str
    platform: AgentPlatform
    config: Optional[dict] = None


class AgentHeartbeat(BaseModel):
    cpu_usage: Optional[float] = None
    ram_usage: Optional[float] = None
    disk_usage: Optional[float] = None
    agent_version: Optional[str] = None


class AgentConfig(BaseModel):
    config: dict


class AgentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    asset_id: UUID
    agent_version: str
    status: AgentStatus
    platform: AgentPlatform
    last_heartbeat: Optional[datetime] = None
    cpu_usage: Optional[float] = None
    ram_usage: Optional[float] = None
    disk_usage: Optional[float] = None
    installed_at: datetime
    config: Optional[dict] = None


class AgentListResponse(BaseModel):
    items: list[AgentResponse]
    total: int
    skip: int
    limit: int


class AgentStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    total: int
    online: int
    offline: int
    error: int


@router.get("/stats", response_model=AgentStats)
async def get_agent_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AgentService.get_stats(db)


@router.get("/", response_model=AgentListResponse)
async def list_agents(
    agent_status: Optional[AgentStatus] = Query(None, alias="status"),
    platform: Optional[AgentPlatform] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agents, total = await AgentService.list_agents(
        db,
        status=agent_status,
        platform=platform,
        skip=skip,
        limit=limit,
    )
    return AgentListResponse(
        items=[AgentResponse.model_validate(a) for a in agents],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(
    agent_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent = await AgentService.get_by_id(db, agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return agent


@router.post("/register", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def register_agent(
    data: AgentRegister,
    db: AsyncSession = Depends(get_db),
):
    from backend.services.asset_service import AssetService

    asset = await AssetService.get_by_id(db, data.asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    agent = await AgentService.register_agent(
        db,
        asset_id=data.asset_id,
        agent_version=data.agent_version,
        platform=data.platform,
        config=data.config,
    )
    return agent


@router.post("/{agent_id}/heartbeat", response_model=AgentResponse)
async def agent_heartbeat(
    agent_id: UUID,
    data: AgentHeartbeat,
    db: AsyncSession = Depends(get_db),
):
    agent = await AgentService.get_by_id(db, agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return await AgentService.heartbeat(
        db,
        agent,
        cpu_usage=data.cpu_usage,
        ram_usage=data.ram_usage,
        disk_usage=data.disk_usage,
        agent_version=data.agent_version,
    )


@router.put("/{agent_id}/config", response_model=AgentResponse)
async def update_agent_config(
    agent_id: UUID,
    data: AgentConfig,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent = await AgentService.get_by_id(db, agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return await AgentService.update_config(db, agent, data.config)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_agent(
    agent_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent = await AgentService.get_by_id(db, agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    await AgentService.delete_agent(db, agent)
