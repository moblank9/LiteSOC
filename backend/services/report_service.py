from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.report import Report, ReportType, ReportStatus


class ReportService:
    @staticmethod
    async def get_by_id(db: AsyncSession, report_id: UUID) -> Optional[Report]:
        result = await db.execute(select(Report).where(Report.id == report_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_reports(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Report], int]:
        count_result = await db.execute(select(func.count()).select_from(Report))
        total = count_result.scalar()
        query = (
            select(Report)
            .order_by(Report.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def create_report(
        db: AsyncSession,
        title: str,
        report_type: ReportType,
        period_start: datetime,
        period_end: datetime,
        description: Optional[str] = None,
        created_by: Optional[UUID] = None,
    ) -> Report:
        report = Report(
            title=title,
            report_type=report_type,
            period_start=period_start,
            period_end=period_end,
            description=description,
            created_by=created_by,
            status=ReportStatus.pending,
        )
        db.add(report)
        await db.flush()
        await db.refresh(report)
        return report

    @staticmethod
    async def update_report(
        db: AsyncSession,
        report: Report,
        status: Optional[ReportStatus] = None,
        content: Optional[dict] = None,
        file_path: Optional[str] = None,
    ) -> Report:
        if status is not None:
            report.status = status
        if content is not None:
            report.content = content
        if file_path is not None:
            report.file_path = file_path
        report.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(report)
        return report

    @staticmethod
    async def delete_report(db: AsyncSession, report: Report) -> None:
        await db.delete(report)
        await db.flush()
