from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
from enum import Enum

class WebsiteStatus(str, Enum):
    WEBSITE_LISTED = "Website listed"
    NO_WEBSITE_LISTED = "No website listed"
    UNKNOWN = "Unknown"

class BusinessQuery(BaseModel):
    query: str = Field(..., description="Business category or search term, e.g. cafe, dentist")
    location: str = Field(..., description="City name or location, e.g. Vijayawada")
    limit: Optional[int] = Field(20, ge=1, le=100)

class BusinessResult(BaseModel):
    id: Optional[int] = None
    osm_id: Optional[str] = Field(None, description="Stable external identifier (e.g. node/12345)")
    name: str
    category: str
    address: Optional[str] = None
    city: str
    phone: Optional[str] = None
    website: Optional[str] = None
    website_status: WebsiteStatus = WebsiteStatus.UNKNOWN
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    source: str = Field("openstreetmap", description="Discovery data source")

    model_config = ConfigDict(from_attributes=True)
