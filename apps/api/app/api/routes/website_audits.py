import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.schemas.website_audit import WebsiteAuditResult
from app.services.website_audit import website_audit_service

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/leads/{lead_id}/website-audits", response_model=WebsiteAuditResult, status_code=status.HTTP_201_CREATED)
async def trigger_website_audit(lead_id: int, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    try:
        return await website_audit_service.run_audit(db, lead_id, current_user_id)
    except ValueError as e:
        msg = str(e)
        if "not found" in msg.lower():
            raise HTTPException(status_code=404, detail=msg)
        raise HTTPException(status_code=400, detail=msg)
    except Exception as e:
        logger.error("Error running website audit for lead %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while executing website audit.")

@router.get("/leads/{lead_id}/website-audits", response_model=List[WebsiteAuditResult])
def list_lead_audits(lead_id: int, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    try:
        return website_audit_service.get_lead_audits(db, lead_id, current_user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Error listing audits for lead %d: %s", lead_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while retrieving audits.")

@router.get("/website-audits/{audit_id}", response_model=WebsiteAuditResult)
def get_audit(audit_id: int, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    try:
        return website_audit_service.get_audit(db, audit_id, current_user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Error retrieving audit %d: %s", audit_id, str(e))
        raise HTTPException(status_code=500, detail="Internal server error while retrieving audit.")
