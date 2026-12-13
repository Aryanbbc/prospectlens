from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List, Optional
import logging

from app.models.business import BusinessModel
from app.models.intelligence import LeadScoreSnapshot
from app.models.lead import LeadModel, LeadStatusEnum
from app.schemas.lead import LeadCreate, LeadUpdate, LeadStatus

logger = logging.getLogger(__name__)

class LeadError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code

class LeadNotFoundError(LeadError):
    def __init__(self, message: str = "Lead not found."):
        super().__init__(message, status_code=404)

class DuplicateLeadError(LeadError):
    def __init__(self, message: str = "This business is already saved as a lead."):
        super().__init__(message, status_code=409)

class LeadService:
    def create_lead(self, db: Session, payload: LeadCreate, user_id: str) -> LeadModel:
        # user_id is the trusted Clerk subject from get_current_user_id.
        # Required — never defaulted: unowned leads must not be creatable.
        # Resolve business details
        biz_data = None
        if payload.business:
            biz_data = payload.business.model_dump()
        else:
            biz_data = {
                "osm_id": payload.osm_id,
                "name": payload.name,
                "category": payload.category,
                "address": payload.address,
                "city": payload.city,
                "phone": payload.phone,
                "website": payload.website,
                "website_status": payload.website_status.value if hasattr(payload.website_status, "value") else payload.website_status,
                "latitude": payload.latitude,
                "longitude": payload.longitude,
                "source": payload.source or "openstreetmap"
            }

        osm_id = biz_data.get("osm_id")
        source = biz_data.get("source", "openstreetmap")
        name = biz_data.get("name")
        category = biz_data.get("category")
        city = biz_data.get("city")

        if not osm_id or not name or not category or not city:
            raise LeadError("Missing required business fields (osm_id, name, category, city).", status_code=400)

        try:
            # Check if business already exists by (source, osm_id)
            business = db.query(BusinessModel).filter(
                BusinessModel.source == source,
                BusinessModel.osm_id == osm_id
            ).first()

            if not business:
                business = BusinessModel(
                    source=source,
                    osm_id=osm_id,
                    name=name,
                    category=category,
                    address=biz_data.get("address"),
                    city=city,
                    phone=biz_data.get("phone"),
                    website=biz_data.get("website"),
                    website_status=biz_data.get("website_status", "Unknown"),
                    latitude=biz_data.get("latitude"),
                    longitude=biz_data.get("longitude")
                )
                db.add(business)
                db.flush() # Flush to get business.id without committing transaction yet

            # Duplicate is per-user: the same shared business may be saved
            # independently by different users.
            existing_lead = db.query(LeadModel).filter(
                LeadModel.business_id == business.id,
                LeadModel.user_id == user_id,
            ).first()
            if existing_lead:
                raise DuplicateLeadError("This business is already saved as a lead.")

            status_val = payload.status.value if hasattr(payload.status, "value") else (payload.status or LeadStatusEnum.NEW.value)

            lead = LeadModel(
                business_id=business.id,
                user_id=user_id,
                status=status_val,
                notes=payload.notes,
                follow_up_date=payload.follow_up_date
            )
            db.add(lead)
            db.commit()
            db.refresh(lead)
            return lead

        except DuplicateLeadError:
            db.rollback()
            raise
        except IntegrityError as e:
            db.rollback()
            logger.error("Database integrity error while creating lead: %s", str(e))
            raise DuplicateLeadError("A lead or business record with this identifier already exists.")
        except Exception as e:
            db.rollback()
            if isinstance(e, LeadError):
                raise
            logger.error("Unexpected error while creating lead: %s", str(e))
            raise LeadError(f"Failed to create lead: {str(e)}", status_code=500)

    def get_leads(self, db: Session, user_id: str, status: Optional[str] = None, skip: int = 0, limit: int = 50,
                  sort_by: Optional[str] = None, order: str = "desc") -> List[LeadModel]:
        """List leads, optionally sorted by latest opportunity score.

        Latest snapshot per lead is selected database-side via a correlated
        subquery (created_at DESC, id DESC tie-breaker), outer-joined so
        unscored leads remain visible with score=None. Sorting happens in
        SQL before offset/limit. Unscored leads (no snapshot or null score)
        sort last in both directions (score IS NULL first key), with
        LeadModel.id ASC as deterministic tie-breaker. When sort_by is not
        "score", existing default (unordered) behaviour is preserved.
        Read-only: never triggers scoring.
        """
        latest_snapshot_id = (
            db.query(LeadScoreSnapshot.id)
            .filter(LeadScoreSnapshot.lead_id == LeadModel.id)
            .order_by(LeadScoreSnapshot.created_at.desc(), LeadScoreSnapshot.id.desc())
            .limit(1)
            .correlate(LeadModel)
            .scalar_subquery()
        )

        query = (
            db.query(
                LeadModel,
                LeadScoreSnapshot.score,
                LeadScoreSnapshot.id,
                LeadScoreSnapshot.algorithm_version,
            )
            .outerjoin(LeadScoreSnapshot, LeadScoreSnapshot.id == latest_snapshot_id)
            .filter(LeadModel.user_id == user_id)
        )
        if status:
            query = query.filter(LeadModel.status == status)
        if sort_by == "score":
            score_order = (
                LeadScoreSnapshot.score.desc() if order == "desc"
                else LeadScoreSnapshot.score.asc()
            )
            query = query.order_by(
                LeadScoreSnapshot.score.is_(None).asc(),
                score_order,
                LeadModel.id.asc(),
            )

        rows = query.offset(skip).limit(limit).all()
        leads = []
        for lead, score, snapshot_id, algorithm_version in rows:
            lead.opportunity_score = score
            lead.score_snapshot_id = snapshot_id
            lead.score_algorithm_version = algorithm_version
            leads.append(lead)
        return leads

    def get_lead_by_id(self, db: Session, lead_id: int, user_id: str) -> LeadModel:
        # Single-record choke point: id AND owner must both match, so a
        # cross-user probe is indistinguishable from a missing record (404).
        lead = db.query(LeadModel).filter(
            LeadModel.id == lead_id,
            LeadModel.user_id == user_id,
        ).first()
        if not lead:
            raise LeadNotFoundError(f"Lead with id {lead_id} not found.")
        return lead

    def update_lead(self, db: Session, lead_id: int, payload: LeadUpdate, user_id: str) -> LeadModel:
        lead = self.get_lead_by_id(db, lead_id, user_id)

        update_data = payload.model_dump(exclude_unset=True)
        if "status" in update_data and update_data["status"] is not None:
            val = update_data["status"]
            lead.status = val.value if hasattr(val, "value") else val
        if "notes" in update_data:
            lead.notes = update_data["notes"]
        if "follow_up_date" in update_data:
            lead.follow_up_date = update_data["follow_up_date"]

        try:
            db.commit()
            db.refresh(lead)
            return lead
        except Exception as e:
            db.rollback()
            logger.error("Error updating lead id %d: %s", lead_id, str(e))
            raise LeadError(f"Failed to update lead: {str(e)}", status_code=500)

    def delete_lead(self, db: Session, lead_id: int, user_id: str) -> bool:
        lead = self.get_lead_by_id(db, lead_id, user_id)
        try:
            db.delete(lead)
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            logger.error("Error deleting lead id %d: %s", lead_id, str(e))
            raise LeadError(f"Failed to delete lead: {str(e)}", status_code=500)

lead_service = LeadService()
