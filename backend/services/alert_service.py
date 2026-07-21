from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.alert import Alert, AlertSeverity, AlertStatus


class AlertService:
    @staticmethod
    async def get_by_id(db: AsyncSession, alert_id: UUID) -> Optional[Alert]:
        result = await db.execute(select(Alert).where(Alert.id == alert_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_alerts(
        db: AsyncSession,
        severity: Optional[AlertSeverity] = None,
        status: Optional[AlertStatus] = None,
        owner_id: Optional[UUID] = None,
        hostname: Optional[str] = None,
        source_ip: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 50,
        sort_by: str = "timestamp",
        sort_order: str = "desc",
    ) -> tuple[list[Alert], int]:
        filters = []
        if severity:
            filters.append(Alert.severity == severity)
        if status:
            filters.append(Alert.status == status)
        if owner_id:
            filters.append(Alert.owner_id == owner_id)
        if hostname:
            filters.append(Alert.hostname.ilike(f"%{hostname}%"))
        if source_ip:
            filters.append(Alert.source_ip == source_ip)
        if date_from:
            filters.append(Alert.timestamp >= date_from)
        if date_to:
            filters.append(Alert.timestamp <= date_to)

        query = select(Alert)
        count_query = select(func.count()).select_from(Alert)

        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        sort_column = getattr(Alert, sort_by, Alert.timestamp)
        if sort_order == "asc":
            query = query.order_by(sort_column.asc())
        else:
            query = query.order_by(sort_column.desc())

        query = query.offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def update_status(
        db: AsyncSession, alert: Alert, new_status: AlertStatus
    ) -> Alert:
        alert.status = new_status
        alert.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(alert)
        return alert

    @staticmethod
    async def assign_alert(db: AsyncSession, alert: Alert, user_id: UUID) -> Alert:
        alert.owner_id = user_id
        alert.status = AlertStatus.investigating
        alert.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(alert)
        return alert

    @staticmethod
    async def add_notes(db: AsyncSession, alert: Alert, notes: str) -> Alert:
        existing = alert.notes or ""
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        new_entry = f"[{timestamp}] {notes}"
        alert.notes = f"{existing}\n{new_entry}".strip() if existing else new_entry
        alert.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(alert)
        return alert

    @staticmethod
    async def escalate(db: AsyncSession, alert: Alert) -> Alert:
        severity_order = [
            AlertSeverity.info,
            AlertSeverity.low,
            AlertSeverity.medium,
            AlertSeverity.high,
            AlertSeverity.critical,
        ]
        current_idx = severity_order.index(alert.severity)
        if current_idx < len(severity_order) - 1:
            alert.severity = severity_order[current_idx + 1]
        alert.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(alert)
        return alert

    @staticmethod
    async def delete_alert(db: AsyncSession, alert: Alert) -> None:
        await db.delete(alert)
        await db.flush()

    @staticmethod
    async def get_stats(db: AsyncSession) -> dict:
        total_result = await db.execute(select(func.count()).select_from(Alert))
        total = total_result.scalar()

        status_query = select(Alert.status, func.count()).group_by(Alert.status)
        status_result = await db.execute(status_query)
        by_status = {row[0].value: row[1] for row in status_result.all()}

        severity_query = select(Alert.severity, func.count()).group_by(Alert.severity)
        severity_result = await db.execute(severity_query)
        by_severity = {row[0].value: row[1] for row in severity_result.all()}

        unassigned_result = await db.execute(
            select(func.count()).select_from(Alert).where(Alert.owner_id.is_(None))
        )
        unassigned = unassigned_result.scalar()

        return {
            "total": total,
            "by_status": by_status,
            "by_severity": by_severity,
            "unassigned": unassigned,
        }
