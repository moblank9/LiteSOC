import uuid
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, String, Float, Enum, DateTime, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID

from backend.database.connection import Base


class AgentStatus(str, enum.Enum):
    online = "online"
    offline = "offline"
    error = "error"
    updating = "updating"


class AgentPlatform(str, enum.Enum):
    linux = "linux"
    windows = "windows"


class Agent(Base):
    __tablename__ = "agents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id = Column(UUID(as_uuid=True), ForeignKey("assets.id"), nullable=False, index=True)
    agent_version = Column(String(50), nullable=False)
    status = Column(Enum(AgentStatus), nullable=False, default=AgentStatus.offline)
    platform = Column(Enum(AgentPlatform), nullable=False)
    last_heartbeat = Column(DateTime(timezone=True), nullable=True)
    cpu_usage = Column(Float, nullable=True)
    ram_usage = Column(Float, nullable=True)
    disk_usage = Column(Float, nullable=True)
    installed_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    config = Column(JSON, nullable=True)
