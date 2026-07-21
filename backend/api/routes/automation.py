from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.playbook import Playbook, PlaybookExecution, TriggerType, ExecutionStatus
from backend.models.user import User
from backend.services.playbook_service import PlaybookService

router = APIRouter(prefix="/automation", tags=["automation"])


class PlaybookCreate(BaseModel):
    name: str
    description: Optional[str] = None
    trigger_type: TriggerType
    trigger_condition: Optional[dict] = None
    actions: list[dict]


class PlaybookUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    trigger_type: Optional[TriggerType] = None
    trigger_condition: Optional[dict] = None
    actions: Optional[list[dict]] = None
    is_active: Optional[bool] = None


class PlaybookResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    description: Optional[str] = None
    trigger_type: TriggerType
    trigger_condition: Optional[dict] = None
    actions: list
    is_active: bool
    created_by: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class PlaybookListResponse(BaseModel):
    items: list[PlaybookResponse]
    total: int
    skip: int
    limit: int


class PlaybookExecute(BaseModel):
    alert_id: Optional[UUID] = None
    incident_id: Optional[UUID] = None


class ExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    playbook_id: UUID
    incident_id: Optional[UUID] = None
    alert_id: Optional[UUID] = None
    status: ExecutionStatus
    results: Optional[list] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    executed_by: Optional[UUID] = None
    error_message: Optional[str] = None


class ExecutionListResponse(BaseModel):
    items: list[ExecutionResponse]
    total: int
    skip: int
    limit: int


# --- Playbook endpoints ---

@router.get("/playbooks", response_model=PlaybookListResponse)
async def list_playbooks(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    playbooks, total = await PlaybookService.list_playbooks(db, skip=skip, limit=limit)
    return PlaybookListResponse(
        items=[PlaybookResponse.model_validate(p) for p in playbooks],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post("/playbooks", response_model=PlaybookResponse, status_code=status.HTTP_201_CREATED)
async def create_playbook(
    data: PlaybookCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    playbook = await PlaybookService.create_playbook(
        db,
        name=data.name,
        trigger_type=data.trigger_type,
        actions=data.actions,
        description=data.description,
        trigger_condition=data.trigger_condition,
        created_by=current_user.id,
    )
    return playbook


@router.get("/playbooks/{playbook_id}", response_model=PlaybookResponse)
async def get_playbook(
    playbook_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    playbook = await PlaybookService.get_by_id(db, playbook_id)
    if not playbook:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playbook not found")
    return playbook


@router.put("/playbooks/{playbook_id}", response_model=PlaybookResponse)
async def update_playbook(
    playbook_id: UUID,
    data: PlaybookUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    playbook = await PlaybookService.get_by_id(db, playbook_id)
    if not playbook:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playbook not found")
    return await PlaybookService.update_playbook(
        db,
        playbook,
        name=data.name,
        description=data.description,
        trigger_type=data.trigger_type,
        trigger_condition=data.trigger_condition,
        actions=data.actions,
        is_active=data.is_active,
    )


@router.delete("/playbooks/{playbook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_playbook(
    playbook_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    playbook = await PlaybookService.get_by_id(db, playbook_id)
    if not playbook:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playbook not found")
    await PlaybookService.delete_playbook(db, playbook)


@router.post(
    "/playbooks/{playbook_id}/execute",
    response_model=ExecutionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def execute_playbook(
    playbook_id: UUID,
    data: PlaybookExecute,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    playbook = await PlaybookService.get_by_id(db, playbook_id)
    if not playbook:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playbook not found")
    if not playbook.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Playbook is not active",
        )
    return await PlaybookService.execute_playbook(
        db,
        playbook,
        executed_by=current_user.id,
        alert_id=data.alert_id,
        incident_id=data.incident_id,
    )


# --- Execution endpoints ---

@router.get("/executions", response_model=ExecutionListResponse)
async def list_executions(
    playbook_id: Optional[UUID] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    executions, total = await PlaybookService.list_executions(
        db, playbook_id=playbook_id, skip=skip, limit=limit
    )
    return ExecutionListResponse(
        items=[ExecutionResponse.model_validate(e) for e in executions],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/executions/{execution_id}", response_model=ExecutionResponse)
async def get_execution(
    execution_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    execution = await PlaybookService.get_execution_by_id(db, execution_id)
    if not execution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found")
    return execution


@router.post(
    "/executions/{execution_id}/cancel",
    response_model=ExecutionResponse,
)
async def cancel_execution(
    execution_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    execution = await PlaybookService.get_execution_by_id(db, execution_id)
    if not execution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found")
    if execution.status in (ExecutionStatus.completed, ExecutionStatus.cancelled):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel execution in {execution.status.value} state",
        )
    return await PlaybookService.cancel_execution(db, execution)
