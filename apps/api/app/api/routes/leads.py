import logging
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional, Literal

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.schemas.lead import LeadCreate, LeadUpdate, LeadResult, LeadStatus
from app.services.leads import lead_service, LeadError, LeadNotFoundError, DuplicateLeadError
from app.services.scoring import ScoringService
from app.schemas.intelligence import LeadScoreResponse

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("", response_model=LeadResult, status_code=status.HTTP_201_CREATED)
def create_lead(payload: LeadCreate, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    try:
        return lead_service.create_lead(db, payload, current_user_id)
    except DuplicateLeadError as e:
        logger.warning("Duplicate lead save attempt: %s", str(e))
        raise HTTPException(status_code=409, detail=str(e))
    except LeadError as e:
        logger.warning("Lead creation error: %s", str(e))
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error("Unexpected error creating lead: %s", str(e))
        raise HTTPException(status_code=500, detail="Internal server error while saving lead.")

@router.get("", response_model=List[LeadResult])
def list_leads(
    status: Optional[LeadStatus] = Query(None, description="Filter by lead status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    sort_by: Optional[Literal["score"]] = Query(None, description="Sort field; only 'score' is supported"),
    order: Literal["asc", "desc"] = Query("desc", description="Sort direction for sort_by=score: 'asc' or 'desc'"),
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user_id)
):
    try:
        status_val = status.value if status else None
        return lead_service.get_leads(db, current_user_id, status=status_val, skip=skip, limit=limit, sort_by=sort_by, order=order)
    except Exception as e:
        logger.error("Error listing leads: %s", str(e))
        raise HTTPException(status_code=500, detail="Internal server error while retrieving leads.")

@router.get("/{lead_id}", response_model=LeadResult)
def get_lead(lead_id: int, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    try:
        return lead_service.get_lead_by_id(db, lead_id, current_user_id)
    except LeadNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except LeadError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error("Error retrieving lead id %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while retrieving lead.")

@router.patch("/{lead_id}", response_model=LeadResult)
def update_lead(lead_id: int, payload: LeadUpdate, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    try:
        return lead_service.update_lead(db, lead_id, payload, current_user_id)
    except LeadNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except LeadError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error("Error updating lead id %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while updating lead.")

@router.get("/{lead_id}/score", response_model=LeadScoreResponse)
def get_lead_score(lead_id: int, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    try:
        # 1. Verify lead exists (raises LeadNotFoundError if not found)
        lead_service.get_lead_by_id(db, lead_id, current_user_id)

        # 2. Retrieve latest score snapshot
        snapshot = ScoringService.get_latest_snapshot(lead_id, db)
        if not snapshot:
            raise HTTPException(status_code=404, detail=f"No score snapshot found for lead id {lead_id}.")

        # 3. Return persisted breakdown verbatim. Never enrich from the
        # current SignalDefinition table: historical explanations must
        # remain stable. Legacy snapshots predating metadata capture
        # lack title/explanation/metadata_source keys; surface those
        # explicitly as unavailable instead of silently enriching.
        breakdown = dict(snapshot.breakdown or {})
        signals_considered = breakdown.get("signals_considered", []) or []

        normalized_signals = []
        for sig in signals_considered:
            sig_data = dict(sig) if isinstance(sig, dict) else {}
            if "metadata_source" in sig_data:
                # Captured at scoring time (values may legitimately be null
                # when no definition existed then).
                sig_data.setdefault("title", None)
                sig_data.setdefault("explanation", None)
            elif "title" in sig_data or "explanation" in sig_data:
                sig_data["metadata_source"] = "snapshot"
                sig_data.setdefault("title", None)
                sig_data.setdefault("explanation", None)
            else:
                # Legacy snapshot: metadata was never captured.
                sig_data["title"] = None
                sig_data["explanation"] = None
                sig_data["metadata_source"] = "unavailable"
            normalized_signals.append(sig_data)

        return {
            "lead_id": snapshot.lead_id,
            "score": snapshot.score,
            "status": snapshot.status,
            "algorithm_version": snapshot.algorithm_version,
            "snapshot_id": snapshot.id,
            "source_audit_id": snapshot.audit_id,
            "created_at": snapshot.created_at,
            "signals_considered": normalized_signals,
            "signals_excluded": breakdown.get("signals_excluded", []) or [],
            "category_totals": breakdown.get("category_totals", {}) or {},
            "calculation": breakdown.get("calculation", {}) or {},
        }
    except LeadNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error retrieving score for lead id %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while retrieving lead score.")

@router.delete("/{lead_id}")
def delete_lead(lead_id: int, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    try:
        lead_service.delete_lead(db, lead_id, current_user_id)
        return {"message": "Lead deleted successfully", "id": lead_id}
    except LeadNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except LeadError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error("Error deleting lead id %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while deleting lead.")
