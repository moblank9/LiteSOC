import uuid
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, String, Boolean, Enum, DateTime
from sqlalchemy.dialects.postgresql import UUID, INET

from backend.database.connection import Base


class OsType(str, enum.Enum):
    linux = "linux"
    windows = "windows"
    macos = "macos"
    other = "other"


class AssetType(str, enum.Enum):
    workstation = "workstation"
    server = "server"
    router = "router"
    switch = "switch"
    firewall = "firewall"
    printer = "printer"
    iot = "iot"
    other = "other"


class PatchStatus(str, enum.Enum):
    up_to_date = "up_to_date"
    outdated = "outdated"
    unknown = "unknown"


class Asset(Base):
    __tablename__ = "assets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hostname = Column(String(255), nullable=False, index=True)
    ip_address = Column(INET, nullable=False, index=True)
    mac_address = Column(String(17), nullable=True)
    os_type = Column(Enum(OsType), nullable=False)
    os_version = Column(String(100), nullable=True)
    asset_type = Column(Enum(AssetType), nullable=False)
    department = Column(String(100), nullable=True)
    owner = Column(String(150), nullable=True)
    patch_status = Column(Enum(PatchStatus), nullable=False, default=PatchStatus.unknown)
    last_seen = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    is_online = Column(Boolean, nullable=False, default=False)
