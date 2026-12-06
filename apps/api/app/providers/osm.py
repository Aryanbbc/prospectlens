import time
import httpx
import logging
from typing import List, Dict, Any, Optional
from app.providers.base import BaseDiscoveryProvider
from app.schemas.business import WebsiteStatus
from app.core.config import settings

logger = logging.getLogger(__name__)

CATEGORY_MAP = {
    "restaurant": '["amenity"="restaurant"]',
    "cafe": '["amenity"="cafe"]',
    "dentist": '["amenity"="dentist"]',
    "gym": '["leisure"="fitness_centre"]',
    "salon": '["shop"="hairdresser"]',
    "hotel": '["tourism"="hotel"]',
    "pharmacy": '["amenity"="pharmacy"]',
    "supermarket": '["shop"="supermarket"]',
}

class ProviderError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code

class ProviderTimeoutError(ProviderError):
    def __init__(self, message: str = "Upstream discovery provider timeout."):
        super().__init__(message, status_code=504)

class ProviderRateLimitError(ProviderError):
    def __init__(self, message: str = "Upstream discovery provider rate limit exceeded."):
        super().__init__(message, status_code=503)

class OSMProvider(BaseDiscoveryProvider):
    def __init__(self):
        self.nominatim_url = settings.NOMINATIM_URL
        self.overpass_url = settings.OVERPASS_URL
        self.headers = {
            "User-Agent": "ProspectLens/0.1.0 (contact@prospectlens.org)"
        }
        if settings.OVERPASS_API_KEY:
            self.headers["X-API-Key"] = settings.OVERPASS_API_KEY

        # Cache stores key -> (timestamp, data)
        self.cache: Dict[str, tuple[float, Any]] = {}

    def _get_from_cache(self, key: str) -> Optional[Any]:
        if key in self.cache:
            timestamp, data = self.cache[key]
            if time.time() - timestamp < settings.CACHE_TTL_SECONDS:
                return data
            else:
                del self.cache[key]
        return None

    def clear_cache(self):
        self.cache.clear()

    def _set_cache(self, key: str, data: Any):
        self.cache[key] = (time.time(), data)

    async def _get_bbox(self, city: str) -> List[float]:
        cache_key = f"bbox:{city.lower().strip()}"
        cached = self._get_from_cache(cache_key)
        if cached is not None:
            return cached

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    self.nominatim_url,
                    params={"q": city, "format": "json", "limit": 1, "addressdetails": 1},
                    headers={"User-Agent": self.headers["User-Agent"]}
                )
                if response.status_code == 429:
                    raise ProviderRateLimitError("Nominatim rate limit exceeded (HTTP 429).")
                response.raise_for_status()
                data = response.json()
        except httpx.TimeoutException as e:
            logger.error("OSMProvider - Nominatim timeout for city '%s': %s", city, str(e))
            raise ProviderTimeoutError("Nominatim geocoding timeout.")
        except httpx.HTTPError as e:
            logger.error("OSMProvider - Nominatim HTTP error for city '%s': %s", city, str(e))
            raise ProviderError(f"Nominatim error: {str(e)}")

        if not data:
            logger.warning("OSMProvider - city not found: %s", city)
            raise ValueError(f"City '{city}' not found.")
        
        try:
            raw_bbox = data[0].get("boundingbox")
            if not raw_bbox or len(raw_bbox) != 4:
                raise ValueError("Bounding box missing or invalid length.")
            
            bbox = [float(x) for x in raw_bbox] # [south, north, west, east]
            south, north, west, east = bbox[0], bbox[1], bbox[2], bbox[3]

            if not (-90 <= south <= 90 and -90 <= north <= 90):
                raise ValueError(f"Latitude out of range: south={south}, north={north}")
            if not (-180 <= west <= 180 and -180 <= east <= 180):
                raise ValueError(f"Longitude out of range: west={west}, east={east}")
            if south >= north:
                raise ValueError(f"Invalid bounding box: south ({south}) must be less than north ({north})")
            if west >= east:
                raise ValueError(f"Invalid bounding box: west ({west}) must be less than east ({east})")

        except (KeyError, ValueError, IndexError, TypeError) as e:
            logger.error("OSMProvider - Invalid boundingbox format from Nominatim for city '%s': %s", city, str(e))
            raise ProviderError(f"Invalid geocoding response format: {str(e)}")

        self._set_cache(cache_key, bbox)
        return bbox

    async def search(self, category: str, city: str, limit: int = 50) -> List[Dict[str, Any]]:
        if category not in CATEGORY_MAP:
            logger.warning("OSMProvider - unsupported category: %s", category)
            raise ValueError(f"Unsupported category: {category}")
        
        cache_key = f"search:{city.lower().strip()}:{category}:{limit}"
        cached = self._get_from_cache(cache_key)
        if cached is not None:
            return cached

        bbox = await self._get_bbox(city)
        # Nominatim order: [south, north, west, east]
        # Overpass order: (south, west, north, east) -> bbox[0], bbox[2], bbox[1], bbox[3]
        overpass_bbox = f"{bbox[0]},{bbox[2]},{bbox[1]},{bbox[3]}"
        
        tag_filter = CATEGORY_MAP[category]
        query = f"""
        [out:json][timeout:{settings.OVERPASS_TIMEOUT}];
        (
            node{tag_filter}({overpass_bbox});
            way{tag_filter}({overpass_bbox});
            relation{tag_filter}({overpass_bbox});
        );
        out center {limit};
        """
        
        try:
            async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT) as client:
                response = await client.post(
                    self.overpass_url,
                    data=query,
                    headers=self.headers
                )
                if response.status_code == 429:
                    raise ProviderRateLimitError("Overpass rate limit exceeded (HTTP 429).")
                if response.status_code == 401:
                    raise ProviderError("Overpass authentication failed (HTTP 401 Unauthorized).", status_code=401)
                if response.status_code in (502, 503, 504):
                    raise ProviderError(f"Overpass upstream error (HTTP {response.status_code})", status_code=response.status_code)
                response.raise_for_status()

                content_type = response.headers.get("content-type", "")
                if "application/json" not in content_type.lower():
                    logger.error("OSMProvider - Overpass returned non-JSON content-type: %s", content_type)
                    raise ProviderError("Upstream provider returned an invalid HTML or non-JSON error page.")

                try:
                    data = response.json()
                except Exception as e:
                    logger.error("OSMProvider - Failed to parse Overpass JSON response: %s", str(e))
                    raise ProviderError("Failed to parse provider response.")

        except httpx.TimeoutException as e:
            logger.error("OSMProvider - Overpass timeout for city '%s', category '%s': %s", city, category, str(e))
            raise ProviderTimeoutError("Overpass query timed out.")
        except httpx.HTTPError as e:
            logger.error("OSMProvider - Overpass HTTP error for city '%s', category '%s': %s", city, category, str(e))
            raise ProviderError(f"Overpass communication error: {str(e)}")

        remarks = data.get("remark", "")
        if "runtime error" in remarks.lower() or "timeout" in remarks.lower():
            logger.error("OSMProvider - Overpass runtime error in JSON response: %s", remarks)
            raise ProviderTimeoutError("Overpass execution timed out or encountered runtime error.")

        elements = data.get("elements", [])
        results = self._normalize_results(elements, category, city)
        self._set_cache(cache_key, results)
        return results

    def _normalize_results(self, elements: List[Dict[str, Any]], category: str, city: str) -> List[Dict[str, Any]]:
        normalized = []
        for el in elements:
            tags = el.get("tags", {})
            name = tags.get("name")
            if not name:
                continue
            
            website = tags.get("website") or tags.get("contact:website")
            
            normalized.append({
                "osm_id": f"{el['type']}/{el['id']}",
                "name": name,
                "category": category,
                "address": tags.get("addr:full") or f"{tags.get('addr:street', '')} {tags.get('addr:housenumber', '')}".strip(),
                "city": city,
                "phone": tags.get("phone") or tags.get("contact:phone"),
                "website": website,
                "website_status": WebsiteStatus.WEBSITE_LISTED.value if website else WebsiteStatus.NO_WEBSITE_LISTED.value,
                "latitude": el.get("lat") or el.get("center", {}).get("lat"),
                "longitude": el.get("lon") or el.get("center", {}).get("lon"),
                "source": "openstreetmap",
            })
        return normalized
