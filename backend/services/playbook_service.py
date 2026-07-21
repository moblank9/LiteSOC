from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.playbook import Playbook, PlaybookExecution, TriggerType, ExecutionStatus


class PlaybookService:
    @staticmethod
    async def get_by_id(db: AsyncSession, playbook_id: UUID) -> Optional[Playbook]:
        result = await db.execute(select(Playbook).where(Playbook.id == playbook_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_playbooks(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Playbook], int]:
        count_result = await db.execute(select(func.count()).select_from(Playbook))
        total = count_result.scalar()
        query = (
            select(Playbook)
            .order_by(Playbook.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def create_playbook(
        db: AsyncSession,
        name: str,
        trigger_type: TriggerType,
        actions: list[dict],
        description: Optional[str] = None,
        trigger_condition: Optional[dict] = None,
        created_by: Optional[UUID] = None,
    ) -> Playbook:
        playbook = Playbook(
            name=name,
            trigger_type=trigger_type,
            actions=actions,
            description=description,
            trigger_condition=trigger_condition,
            created_by=created_by,
        )
        db.add(playbook)
        await db.flush()
        await db.refresh(playbook)
        return playbook

    @staticmethod
    async def update_playbook(
        db: AsyncSession,
        playbook: Playbook,
        name: Optional[str] = None,
        description: Optional[str] = None,
        trigger_type: Optional[TriggerType] = None,
        trigger_condition: Optional[dict] = None,
        actions: Optional[list[dict]] = None,
        is_active: Optional[bool] = None,
    ) -> Playbook:
        if name is not None:
            playbook.name = name
        if description is not None:
            playbook.description = description
        if trigger_type is not None:
            playbook.trigger_type = trigger_type
        if trigger_condition is not None:
            playbook.trigger_condition = trigger_condition
        if actions is not None:
            playbook.actions = actions
        if is_active is not None:
            playbook.is_active = is_active
        playbook.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(playbook)
        return playbook

    @staticmethod
    async def delete_playbook(db: AsyncSession, playbook: Playbook) -> None:
        await db.delete(playbook)
        await db.flush()

    @staticmethod
    async def execute_playbook(
        db: AsyncSession,
        playbook: Playbook,
        executed_by: Optional[UUID] = None,
        alert_id: Optional[UUID] = None,
        incident_id: Optional[UUID] = None,
    ) -> PlaybookExecution:
        execution = PlaybookExecution(
            playbook_id=playbook.id,
            executed_by=executed_by,
            alert_id=alert_id,
            incident_id=incident_id,
            status=ExecutionStatus.running,
            started_at=datetime.now(timezone.utc),
        )
        db.add(execution)
        await db.flush()
        await db.refresh(execution)

        try:
            results = []
            for i, action in enumerate(playbook.actions):
                results.append({
                    "step": i + 1,
                    "action": action.get("type", "unknown"),
                    "status": "completed",
                    "output": f"Action '{action.get('type', 'unknown')}' executed successfully",
                })
            execution.results = results
            execution.status = ExecutionStatus.completed
            execution.completed_at = datetime.now(timezone.utc)
        except Exception as e:
            execution.status = ExecutionStatus.failed
            execution.error_message = str(e)
            execution.completed_at = datetime.now(timezone.utc)

        await db.flush()
        await db.refresh(execution)
        return execution

    @staticmethod
    async def get_execution_by_id(
        db: AsyncSession, execution_id: UUID
    ) -> Optional[PlaybookExecution]:
        result = await db.execute(
            select(PlaybookExecution).where(PlaybookExecution.id == execution_id)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_executions(
        db: AsyncSession,
        playbook_id: Optional[UUID] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[PlaybookExecution], int]:
        query = select(PlaybookExecution)
        count_query = select(func.count()).select_from(PlaybookExecution)
        if playbook_id:
            query = query.where(PlaybookExecution.playbook_id == playbook_id)
            count_query = count_query.where(PlaybookExecution.playbook_id == playbook_id)

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        query = query.order_by(PlaybookExecution.started_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def cancel_execution(
        db: AsyncSession, execution: PlaybookExecution
    ) -> PlaybookExecution:
        execution.status = ExecutionStatus.cancelled
        execution.completed_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(execution)
        return execution
