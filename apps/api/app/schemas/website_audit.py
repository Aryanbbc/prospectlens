from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
from datetime import datetime
from enum import Enum

class WebsiteAuditStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"

class WebsiteAuditResult(BaseModel):
    id: int
    lead_id: int
    requested_url: str
    status: WebsiteAuditStatus
    error_category: Optional[str] = None

    http_status: Optional[int] = None
    is_reachable: bool = False
    response_time_ms: Optional[float] = None
    response_size_bytes: Optional[int] = None
    content_type: Optional[str] = None

    is_https: bool = False
    tls_verification_status: Optional[bool] = None

    page_title: Optional[str] = None
    meta_description: Optional[str] = None
    has_viewport_tag: bool = False
    tel_link_count: int = 0
    mailto_link_count: int = 0
    image_count: int = 0
    images_with_alt_count: int = 0

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
