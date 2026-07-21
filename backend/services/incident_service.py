from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.incident import (
    Incident,
    IncidentSeverity,
    IncidentStatus,
    IncidentPriority,
    IncidentAlert,
)
from backend.models.alert import Alert


class IncidentService:
    @staticmethod
    async def get_by_id(db: AsyncSession, incident_id: UUID) -> Optional[Incident]:
        result = await db.execute(select(Incident).where(Incident.id == incident_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_incidents(
        db: AsyncSession,
        severity: Optional[IncidentSeverity] = None,
        status: Optional[IncidentStatus] = None,
        priority: Optional[IncidentPriority] = None,
        owner_id: Optional[UUID] = None,
        skip: int = 0,
        limit: int = 50,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> tuple[list[Incident], int]:
        filters = []
        if severity:
            filters.append(Incident.severity == severity)
        if status:
            filters.append(Incident.status == status)
        if priority:
            filters.append(Incident.priority == priority)
        if owner_id:
            filters.append(Incident.owner_id == owner_id)

        query = select(Incident)
        count_query = select(func.count()).select_from(Incident)

        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        sort_column = getattr(Incident, sort_by, Incident.created_at)
        if sort_order == "asc":
            query = query.order_by(sort_column.asc())
        else:
            query = query.order_by(sort_column.desc())

        query = query.offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def create_incident(
        db: AsyncSession,
        title: str,
        severity: IncidentSeverity,
        description: Optional[str] = None,
        priority: IncidentPriority = IncidentPriority.p3,
        owner_id: Optional[UUID] = None,
        evidence: Optional[dict] = None,
    ) -> Incident:
        now = datetime.now(timezone.utc)
        incident = Incident(
            title=title,
            description=description,
            severity=severity,
            priority=priority,
            owner_id=owner_id,
            evidence=evidence,
            timeline=[{"timestamp": now.isoformat(), "action": "created", "details": "Incident created"}],
        )
        db.add(incident)
        await db.flush()
        await db.refresh(incident)
        return incident

    @staticmethod
    async def update_incident(
        db: AsyncSession,
        incident: Incident,
        title: Optional[str] = None,
        description: Optional[str] = None,
        severity: Optional[IncidentSeverity] = None,
        priority: Optional[IncidentPriority] = None,
        evidence: Optional[dict] = None,
    ) -> Incident:
        now = datetime.now(timezone.utc)
        timeline = incident.timeline or []
        changes = []
        if title is not None:
            incident.title = title
            changes.append("title")
        if description is not None:
            incident.description = description
            changes.append("description")
        if severity is not None:
            incident.severity = severity
            changes.append("severity")
        if priority is not None:
            incident.priority = priority
            changes.append("priority")
        if evidence is not None:
            incident.evidence = evidence
            changes.append("evidence")
        if changes:
            timeline.append({"timestamp": now.isoformat(), "action": "updated", "details": f"Updated: {', '.join(changes)}"})
            incident.timeline = timeline
        incident.updated_at = now
        await db.flush()
        await db.refresh(incident)
        return incident

    @staticmethod
    async def update_status(
        db: AsyncSession, incident: Incident, new_status: IncidentStatus
    ) -> Incident:
        now = datetime.now(timezone.utc)
        timeline = incident.timeline or []
        timeline.append({
            "timestamp": now.isoformat(),
            "action": "status_changed",
            "details": f"Status changed from {incident.status.value} to {new_status.value}",
        })
        incident.status = new_status
        incident.timeline = timeline
        incident.updated_at = now
        if new_status == IncidentStatus.closed:
            incident.closed_at = now
        await db.flush()
        await db.refresh(incident)
        return incident

    @staticmethod
    async def assign_owner(
        db: AsyncSession, incident: Incident, user_id: UUID
    ) -> Incident:
        now = datetime.now(timezone.utc)
        timeline = incident.timeline or []
        timeline.append({
            "timestamp": now.isoformat(),
            "action": "assigned",
            "details": f"Incident assigned to user {user_id}",
        })
        incident.owner_id = user_id
        incident.timeline = timeline
        incident.updated_at = now
        await db.flush()
        await db.refresh(incident)
        return incident

    @staticmethod
    async def close_incident(
        db: AsyncSession, incident: Incident, resolution_notes: str
    ) -> Incident:
        now = datetime.now(timezone.utc)
        timeline = incident.timeline or []
        timeline.append({
            "timestamp": now.isoformat(),
            "action": "closed",
            "details": f"Incident closed. Resolution: {resolution_notes}",
        })
        incident.status = IncidentStatus.closed
        incident.closed_at = now
        incident.resolution_notes = resolution_notes
        incident.timeline = timeline
        incident.updated_at = now
        await db.flush()
        await db.refresh(incident)
        return incident

    @staticmethod
    async def add_alert_to_incident(
        db: AsyncSession, incident: Incident, alert: Alert
    ) -> Incident:
        now = datetime.now(timezone.utc)
        timeline = incident.timeline or []
        timeline.append({
            "timestamp": now.isoformat(),
            "action": "alert_added",
            "details": f"Alert {alert.id} linked to incident",
        })
        incident.timeline = timeline
        incident.updated_at = now
        stmt = IncidentAlert.insert().values(incident_id=incident.id, alert_id=alert.id)
        await db.execute(stmt)
        await db.flush()
        await db.refresh(incident)
        return incident

    @staticmethod
    async def get_timeline(db: AsyncSession, incident: Incident) -> list[dict]:
        return incident.timeline or []

    @staticmethod
    async def get_linked_alerts(
        db: AsyncSession, incident_id: UUID
    ) -> list[Alert]:
        query = (
            select(Alert)
            .join(IncidentAlert, IncidentAlert.c.alert_id == Alert.id)
            .where(IncidentAlert.c.incident_id == incident_id)
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_stats(db: AsyncSession) -> dict:
        total_result = await db.execute(select(func.count()).select_from(Incident))
        total = total_result.scalar()

        status_query = select(Incident.status, func.count()).group_by(Incident.status)
        status_result = await db.execute(status_query)
        by_status = {row[0].value: row[1] for row in status_result.all()}

        severity_query = select(Incident.severity, func.count()).group_by(Incident.severity)
        severity_result = await db.execute(severity_query)
        by_severity = {row[0].value: row[1] for row in severity_result.all()}

        priority_query = select(Incident.priority, func.count()).group_by(Incident.priority)
        priority_result = await db.execute(priority_query)
        by_priority = {row[0].value: row[1] for row in priority_result.all()}

        open_result = await db.execute(
            select(func.count()).select_from(Incident).where(
                Incident.status.notin_([IncidentStatus.closed])
            )
        )
        open_count = open_result.scalar()

        return {
            "total": total,
            "open": open_count,
            "by_status": by_status,
            "by_severity": by_severity,
            "by_priority": by_priority,
        }
