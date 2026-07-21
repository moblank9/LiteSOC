import uuid
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, String, Boolean, Enum, DateTime, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, INET, JSON

from backend.database.connection import Base


class EventSource(str, enum.Enum):
    agent = "agent"
    firewall = "firewall"
    ids = "ids"
    ips = "ips"
    webserver = "webserver"
    application = "application"
    auth_system = "auth_system"
    other = "other"


class EventSeverity(str, enum.Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"


class SecurityEvent(Base):
    __tablename__ = "security_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True, default=lambda: datetime.now(timezone.utc))
    hostname = Column(String(255), nullable=False, index=True)
    source = Column(Enum(EventSource), nullable=False)
    severity = Column(Enum(EventSeverity), nullable=False, index=True)
    event_id = Column(String(100), nullable=True)
    event_type = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    user_name = Column(String(150), nullable=True)
    source_ip = Column(INET, nullable=True)
    destination_ip = Column(INET, nullable=True)
    raw_log = Column(Text, nullable=True)
    metadata = Column(JSON, nullable=True)
    processed = Column(Boolean, nullable=False, default=False)
    asset_id = Column(UUID(as_uuid=True), ForeignKey("assets.id"), nullable=True, index=True)
