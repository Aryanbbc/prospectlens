from sqlalchemy import Column, Integer, String, Float, DateTime, UniqueConstraint
from datetime import datetime, timezone
import enum
from app.core.database import Base

class WebsiteStatusEnum(str, enum.Enum):
    WEBSITE_LISTED = "Website listed"
    NO_WEBSITE_LISTED = "No website listed"
    UNKNOWN = "Unknown"

class BusinessModel(Base):
    __tablename__ = "businesses"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String, index=True, nullable=False, default="openstreetmap")
    osm_id = Column(String, index=True, nullable=False)
    name = Column(String, index=True, nullable=False)
    category = Column(String, index=True, nullable=False)
    address = Column(String, nullable=True)
    city = Column(String, index=True, nullable=False)
    phone = Column(String, nullable=True)
    website = Column(String, nullable=True)
    website_status = Column(String, default=WebsiteStatusEnum.UNKNOWN.value, nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (UniqueConstraint('source', 'osm_id', name='_source_osm_id_uc'),)
