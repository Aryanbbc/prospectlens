import logging
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.schemas.intelligence import InsightsResponse
from app.services.insights import insights_service

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/insights", response_model=InsightsResponse)
def get_insights(
    limit: int = Query(10, ge=1, le=50, description="Max items per insight section"),
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user_id)
):
    """Read-only actionable intelligence overview.

    Aggregates evidence from each lead's latest audit and latest score
    snapshot. Never triggers scoring, detection, or writes.
    """
    return insights_service.get_insights(db, current_user_id, limit=limit)
