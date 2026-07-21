from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func, and_, case
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.asset import Asset, OsType, AssetType


class AssetService:
    @staticmethod
    async def get_by_id(db: AsyncSession, asset_id: UUID) -> Optional[Asset]:
        result = await db.execute(select(Asset).where(Asset.id == asset_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_assets(
        db: AsyncSession,
        os_type: Optional[OsType] = None,
        asset_type: Optional[AssetType] = None,
        is_online: Optional[bool] = None,
        department: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Asset], int]:
        filters = []
        if os_type:
            filters.append(Asset.os_type == os_type)
        if asset_type:
            filters.append(Asset.asset_type == asset_type)
        if is_online is not None:
            filters.append(Asset.is_online == is_online)
        if department:
            filters.append(Asset.department.ilike(f"%{department}%"))
        if search:
            search_filter = Asset.hostname.ilike(f"%{search}%")
            filters.append(search_filter)

        query = select(Asset)
        count_query = select(func.count()).select_from(Asset)

        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        query = query.order_by(Asset.created_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def create_asset(
        db: AsyncSession,
        hostname: str,
        ip_address: str,
        os_type: OsType,
        asset_type: AssetType,
        mac_address: Optional[str] = None,
        os_version: Optional[str] = None,
        department: Optional[str] = None,
        owner: Optional[str] = None,
    ) -> Asset:
        asset = Asset(
            hostname=hostname,
            ip_address=ip_address,
            os_type=os_type,
            asset_type=asset_type,
            mac_address=mac_address,
            os_version=os_version,
            department=department,
            owner=owner,
        )
        db.add(asset)
        await db.flush()
        await db.refresh(asset)
        return asset

    @staticmethod
    async def update_asset(
        db: AsyncSession,
        asset: Asset,
        hostname: Optional[str] = None,
        ip_address: Optional[str] = None,
        os_type: Optional[OsType] = None,
        os_version: Optional[str] = None,
        asset_type: Optional[AssetType] = None,
        department: Optional[str] = None,
        owner: Optional[str] = None,
        is_online: Optional[bool] = None,
    ) -> Asset:
        if hostname is not None:
            asset.hostname = hostname
        if ip_address is not None:
            asset.ip_address = ip_address
        if os_type is not None:
            asset.os_type = os_type
        if os_version is not None:
            asset.os_version = os_version
        if asset_type is not None:
            asset.asset_type = asset_type
        if department is not None:
            asset.department = department
        if owner is not None:
            asset.owner = owner
        if is_online is not None:
            asset.is_online = is_online
        asset.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(asset)
        return asset

    @staticmethod
    async def delete_asset(db: AsyncSession, asset: Asset) -> None:
        await db.delete(asset)
        await db.flush()

    @staticmethod
    async def get_stats(db: AsyncSession) -> dict:
        total_result = await db.execute(select(func.count()).select_from(Asset))
        total = total_result.scalar()

        online_result = await db.execute(
            select(func.count()).select_from(Asset).where(Asset.is_online.is_(True))
        )
        online = online_result.scalar()

        offline_result = await db.execute(
            select(func.count()).select_from(Asset).where(Asset.is_online.is_(False))
        )
        offline = offline_result.scalar()

        type_query = select(Asset.asset_type, func.count()).group_by(Asset.asset_type)
        type_result = await db.execute(type_query)
        by_type = {row[0].value: row[1] for row in type_result.all()}

        os_query = select(Asset.os_type, func.count()).group_by(Asset.os_type)
        os_result = await db.execute(os_query)
        by_os = {row[0].value: row[1] for row in os_result.all()}

        return {
            "total": total,
            "online": online,
            "offline": offline,
            "by_type": by_type,
            "by_os": by_os,
        }
