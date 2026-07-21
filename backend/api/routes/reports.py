from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user, require_admin
from backend.database.connection import get_db
from backend.models.report import Report, ReportType, ReportStatus
from backend.models.user import User
from backend.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["reports"])


class ReportCreate(BaseModel):
    title: str
    report_type: ReportType
    period_start: datetime
    period_end: datetime
    description: Optional[str] = None


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    description: Optional[str] = None
    report_type: ReportType
    status: ReportStatus
    period_start: datetime
    period_end: datetime
    content: Optional[dict] = None
    file_path: Optional[str] = None
    created_by: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class ReportListResponse(BaseModel):
    items: list[ReportResponse]
    total: int
    skip: int
    limit: int


@router.get("/", response_model=ReportListResponse)
async def list_reports(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    reports, total = await ReportService.list_reports(db, skip=skip, limit=limit)
    return ReportListResponse(
        items=[ReportResponse.model_validate(r) for r in reports],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    report = await ReportService.get_by_id(db, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report


@router.post("/generate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def generate_report(
    data: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    report = await ReportService.create_report(
        db,
        title=data.title,
        report_type=data.report_type,
        period_start=data.period_start,
        period_end=data.period_end,
        description=data.description,
        created_by=current_user.id,
    )
    content = {
        "summary": {
            "period": f"{data.period_start.isoformat()} to {data.period_end.isoformat()}",
            "report_type": data.report_type.value,
            "generated_by": str(current_user.id),
        },
        "alerts": {"total": 0, "by_severity": {}},
        "incidents": {"total": 0, "by_severity": {}},
        "events": {"total": 0},
    }
    report = await ReportService.update_report(
        db, report, status=ReportStatus.completed, content=content
    )
    return report


@router.get("/{report_id}/export")
async def export_report(
    report_id: UUID,
    format: str = Query("json", regex="^(pdf|csv|json)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    report = await ReportService.get_by_id(db, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    if report.status != ReportStatus.completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Report is not yet completed",
        )

    if format == "json":
        import json

        content = json.dumps(report.content or {}, indent=2, default=str)
        return StreamingResponse(
            iter([content]),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="report_{report_id}.json"'
            },
        )
    elif format == "csv":
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Metric", "Value"])
        if report.content:
            for key, value in report.content.items():
                if isinstance(value, dict):
                    for k, v in value.items():
                        writer.writerow([f"{key}.{k}", v])
                else:
                    writer.writerow([key, value])
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="report_{report_id}.csv"'
            },
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="PDF export not yet implemented",
        )


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    report = await ReportService.get_by_id(db, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    await ReportService.delete_report(db, report)
