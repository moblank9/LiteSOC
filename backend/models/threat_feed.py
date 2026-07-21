import uuid
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, String, Boolean, Enum, DateTime, Text, Integer
from sqlalchemy.dialects.postgresql import UUID

from backend.database.connection import Base


class FeedType(str, enum.Enum):
    stix = "stix"
    csv = "csv"
    json_feed = "json"
    misp = "misp"
    custom = "custom"


class ThreatFeed(Base):
    __tablename__ = "threat_feeds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    url = Column(String(2000), nullable=False)
    feed_type = Column(Enum(FeedType), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    refresh_interval_minutes = Column(Integer, nullable=False, default=60)
    last_fetched = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    ioc_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
