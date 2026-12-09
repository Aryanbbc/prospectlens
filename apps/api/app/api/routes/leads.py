import logging
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.database import get_db
from app.schemas.lead import LeadCreate, LeadUpdate, LeadResult, LeadStatus
from app.services.leads import lead_service, LeadError, LeadNotFoundError, DuplicateLeadError

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("", response_model=LeadResult, status_code=status.HTTP_201_CREATED)
def create_lead(payload: LeadCreate, db: Session = Depends(get_db)):
    try:
        return lead_service.create_lead(db, payload)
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
    db: Session = Depends(get_db)
):
    try:
        status_val = status.value if status else None
        return lead_service.get_leads(db, status=status_val, skip=skip, limit=limit)
    except Exception as e:
        logger.error("Error listing leads: %s", str(e))
        raise HTTPException(status_code=500, detail="Internal server error while retrieving leads.")

@router.get("/{lead_id}", response_model=LeadResult)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    try:
        return lead_service.get_lead_by_id(db, lead_id)
    except LeadNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except LeadError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error("Error retrieving lead id %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while retrieving lead.")

@router.patch("/{lead_id}", response_model=LeadResult)
def update_lead(lead_id: int, payload: LeadUpdate, db: Session = Depends(get_db)):
    try:
        return lead_service.update_lead(db, lead_id, payload)
    except LeadNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except LeadError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error("Error updating lead id %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while updating lead.")

@router.delete("/{lead_id}")
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    try:
        lead_service.delete_lead(db, lead_id)
        return {"message": "Lead deleted successfully", "id": lead_id}
    except LeadNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except LeadError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error("Error deleting lead id %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while deleting lead.")
