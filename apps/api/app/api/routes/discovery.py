import logging
from fastapi import APIRouter, Depends, Query, HTTPException
from typing import List
from app.schemas.business import BusinessResult
from app.services.discovery import discovery_service
from app.core.security import get_current_user_id
from app.providers import ProviderError, ProviderTimeoutError, ProviderRateLimitError

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("/search", response_model=List[BusinessResult])
async def search_businesses(
    city: str = Query(..., description="City name (e.g., 'Vijayawada')"),
    category: str = Query(..., description="Business category (restaurant, cafe, dentist, gym, salon, hotel, pharmacy, supermarket)"),
    limit: int = Query(50, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id)
):
    try:
        return await discovery_service.search_businesses(category=category, city=city, limit=limit)
    except ValueError as e:
        logger.warning("Discovery search validation error: %s", str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except ProviderTimeoutError as e:
        logger.error("Discovery search timeout: %s", str(e))
        raise HTTPException(status_code=504, detail="Upstream discovery provider timeout.")
    except ProviderRateLimitError as e:
        logger.error("Discovery search rate limit: %s", str(e))
        raise HTTPException(status_code=503, detail="Discovery provider temporarily busy or rate limited.")
    except ProviderError as e:
        logger.error("Discovery search provider error: %s", str(e))
        raise HTTPException(status_code=e.status_code, detail="Error fetching data from discovery provider.")
    except Exception as e:
        logger.error("Discovery search unexpected error: %s - %s", type(e).__name__, str(e))
        raise HTTPException(status_code=502, detail="Error fetching data from discovery provider.")
