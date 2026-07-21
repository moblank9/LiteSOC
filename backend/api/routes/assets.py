from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user, require_admin
from backend.database.connection import get_db
from backend.models.asset import Asset, OsType, AssetType, PatchStatus
from backend.models.user import User
from backend.services.asset_service import AssetService

router = APIRouter(prefix="/assets", tags=["assets"])


class AssetCreate(BaseModel):
    hostname: str
    ip_address: str
    os_type: OsType
    asset_type: AssetType
    mac_address: Optional[str] = None
    os_version: Optional[str] = None
    department: Optional[str] = None
    owner: Optional[str] = None


class AssetUpdate(BaseModel):
    hostname: Optional[str] = None
    ip_address: Optional[str] = None
    os_type: Optional[OsType] = None
    os_version: Optional[str] = None
    asset_type: Optional[AssetType] = None
    department: Optional[str] = None
    owner: Optional[str] = None
    is_online: Optional[bool] = None


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    hostname: str
    ip_address: str
    mac_address: Optional[str] = None
    os_type: OsType
    os_version: Optional[str] = None
    asset_type: AssetType
    department: Optional[str] = None
    owner: Optional[str] = None
    patch_status: PatchStatus
    last_seen: Optional[datetime] = None
    is_online: bool
    created_at: datetime
    updated_at: datetime


class AssetListResponse(BaseModel):
    items: list[AssetResponse]
    total: int
    skip: int
    limit: int


class AssetStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    total: int
    online: int
    offline: int
    by_type: dict[str, int]
    by_os: dict[str, int]


@router.get("/stats", response_model=AssetStats)
async def get_asset_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AssetService.get_stats(db)


@router.get("/", response_model=AssetListResponse)
async def list_assets(
    os_type: Optional[OsType] = Query(None),
    asset_type: Optional[AssetType] = Query(None),
    is_online: Optional[bool] = Query(None),
    department: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    assets, total = await AssetService.list_assets(
        db,
        os_type=os_type,
        asset_type=asset_type,
        is_online=is_online,
        department=department,
        search=search,
        skip=skip,
        limit=limit,
    )
    return AssetListResponse(
        items=[AssetResponse.model_validate(a) for a in assets],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await AssetService.get_by_id(db, asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


@router.post("/", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
async def register_asset(
    data: AssetCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await AssetService.create_asset(
        db,
        hostname=data.hostname,
        ip_address=data.ip_address,
        os_type=data.os_type,
        asset_type=data.asset_type,
        mac_address=data.mac_address,
        os_version=data.os_version,
        department=data.department,
        owner=data.owner,
    )
    return asset


@router.put("/{asset_id}", response_model=AssetResponse)
async def update_asset(
    asset_id: UUID,
    data: AssetUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await AssetService.get_by_id(db, asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return await AssetService.update_asset(
        db,
        asset,
        hostname=data.hostname,
        ip_address=data.ip_address,
        os_type=data.os_type,
        os_version=data.os_version,
        asset_type=data.asset_type,
        department=data.department,
        owner=data.owner,
        is_online=data.is_online,
    )


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    asset = await AssetService.get_by_id(db, asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    await AssetService.delete_asset(db, asset)


@router.post("/{asset_id}/deregister", response_model=AssetResponse)
async def deregister_asset(
    asset_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await AssetService.get_by_id(db, asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return await AssetService.update_asset(db, asset, is_online=False)
