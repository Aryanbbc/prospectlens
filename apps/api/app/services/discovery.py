from typing import List
from app.providers.osm import OSMProvider
from app.schemas.business import BusinessResult

class DiscoveryService:
    def __init__(self):
        self.provider = OSMProvider()

    async def search_businesses(self, category: str, city: str, limit: int) -> List[BusinessResult]:
        # Provider returns dicts, need to convert to Pydantic models
        raw_results = await self.provider.search(category=category, city=city, limit=limit)
        return [BusinessResult(**res) for res in raw_results]

discovery_service = DiscoveryService()
