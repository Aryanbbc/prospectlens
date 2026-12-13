from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, UniqueConstraint
from datetime import datetime, timezone
import enum
from app.core.database import Base
from sqlalchemy.orm import relationship

class LeadStatusEnum(str, enum.Enum):
    NEW = "new"
    CONTACTED = "contacted"
    INTERESTED = "interested"
    CONVERTED = "converted"
    NOT_INTERESTED = "not_interested"

class LeadModel(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    # Trusted owner: Clerk `sub` claim from the verified session token.
    # Nullable until the founder migration assigns legacy rows; every
    # API-created lead must carry a non-null owner (enforced in service).
    user_id = Column(String(128), nullable=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", name="fk_leads_business_id"), nullable=False, index=True)
    status = Column(String, default=LeadStatusEnum.NEW.value, index=True, nullable=False)
    notes = Column(Text, nullable=True)
    follow_up_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    business = relationship("BusinessModel")

    # One lead per (user, business): different users may save the same
    # shared business independently; the same user saving twice is a 409.
    __table_args__ = (
        UniqueConstraint("user_id", "business_id", name="uq_leads_user_business"),
    )
