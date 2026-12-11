from pydantic import BaseModel, ConfigDict
from typing import Dict, List, Any, Optional
from datetime import datetime

class LeadScoreResponse(BaseModel):
    lead_id: int
    score: Optional[int] = None
    status: str
    algorithm_version: str
    snapshot_id: int
    source_audit_id: Optional[int] = None
    created_at: datetime
    signals_considered: List[Dict[str, Any]]
    signals_excluded: List[Dict[str, Any]]
    category_totals: Dict[str, Any]
    calculation: Dict[str, Any]

    model_config = ConfigDict(from_attributes=True)
