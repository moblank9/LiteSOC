from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user
from backend.config import settings
from backend.database.connection import get_db
from backend.models.user import User
from backend.services.notification_service import NotificationService

router = APIRouter(prefix="/settings", tags=["settings"]


class GeneralSettings(BaseModel):
    project_name: Optional[str] = None
    cors_origins: Optional[list[str]] = None
    access_token_expire_minutes: Optional[int] = None


class NotificationSettings(BaseModel):
    email_webhook: Optional[str] = None
    slack_webhook: Optional[str] = None
    teams_webhook: Optional[str] = None


class SystemInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version: str
    project_name: str
    api_prefix: str
    access_token_expire_minutes: int
    algorithm: str
    uptime_info: str


class NotificationTest(BaseModel):
    webhook_type: str
    webhook_url: str


class NotificationTestResponse(BaseModel):
    success: bool
    type: str
    message: str


class SettingsResponse(BaseModel):
    general: dict
    notifications: dict


class SettingsUpdateResponse(BaseModel):
    message: str
    settings: dict


@router.get("/", response_model=SettingsResponse)
async def get_settings(
    current_user: User = Depends(get_current_user),
):
    general = {
        "project_name": settings.PROJECT_NAME,
        "cors_origins": settings.CORS_ORIGINS,
        "access_token_expire_minutes": settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    }
    notifications = {
        "email_webhook": None,
        "slack_webhook": None,
        "teams_webhook": None,
    }
    return SettingsResponse(general=general, notifications=notifications)


@router.put("/general", response_model=SettingsUpdateResponse)
async def update_general_settings(
    data: GeneralSettings,
    current_user: User = Depends(get_current_user),
):
    updated = {}
    if data.project_name is not None:
        updated["project_name"] = data.project_name
    if data.cors_origins is not None:
        updated["cors_origins"] = data.cors_origins
    if data.access_token_expire_minutes is not None:
        updated["access_token_expire_minutes"] = data.access_token_expire_minutes
    return SettingsUpdateResponse(
        message="General settings updated",
        settings={"general": updated},
    )


@router.put("/notifications", response_model=SettingsUpdateResponse)
async def update_notification_settings(
    data: NotificationSettings,
    current_user: User = Depends(get_current_user),
):
    updated = {}
    if data.email_webhook is not None:
        updated["email_webhook"] = data.email_webhook
    if data.slack_webhook is not None:
        updated["slack_webhook"] = data.slack_webhook
    if data.teams_webhook is not None:
        updated["teams_webhook"] = data.teams_webhook
    return SettingsUpdateResponse(
        message="Notification settings updated",
        settings={"notifications": updated},
    )


@router.get("/system-info", response_model=SystemInfo)
async def get_system_info(
    current_user: User = Depends(get_current_user),
):
    return SystemInfo(
        version="1.0.0",
        project_name=settings.PROJECT_NAME,
        api_prefix=settings.API_V1_PREFIX,
        access_token_expire_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        algorithm=settings.ALGORITHM,
        uptime_info="Running",
    )


@router.post("/test-notification", response_model=NotificationTestResponse)
async def send_test_notification(
    data: NotificationTest,
    current_user: User = Depends(get_current_user),
):
    result = await NotificationService.send_test_notification(
        data.webhook_type, data.webhook_url
    )
    return NotificationTestResponse(**result)
