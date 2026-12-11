from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
from datetime import datetime
from enum import Enum
from app.schemas.business import BusinessResult, WebsiteStatus

class LeadStatus(str, Enum):
    NEW = "new"
    CONTACTED = "contacted"
    INTERESTED = "interested"
    CONVERTED = "converted"
    NOT_INTERESTED = "not_interested"

class LeadCreate(BaseModel):
    # Support nested business object or flat business fields
    business: Optional[BusinessResult] = None

    osm_id: Optional[str] = None
    name: Optional[str] = None
    category: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    website_status: Optional[WebsiteStatus] = WebsiteStatus.UNKNOWN
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    source: Optional[str] = "openstreetmap"

    status: Optional[LeadStatus] = LeadStatus.NEW
    notes: Optional[str] = None
    follow_up_date: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class LeadUpdate(BaseModel):
    status: Optional[LeadStatus] = None
    notes: Optional[str] = None
    follow_up_date: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class LeadResult(BaseModel):
    id: int = Field(..., description="Lead unique identifier")
    status: LeadStatus
    notes: Optional[str] = None
    follow_up_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    business: BusinessResult
    # Latest LeadScoreSnapshot metadata (populated by the list endpoint;
    # null for unscored leads / single-lead responses)
    opportunity_score: Optional[int] = None
    score_snapshot_id: Optional[int] = None
    score_algorithm_version: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
