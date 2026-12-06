from abc import ABC, abstractmethod
from typing import List, Dict, Any

class BaseDiscoveryProvider(ABC):
    @abstractmethod
    async def search(self, category: str, city: str, limit: int = 50) -> List[Dict[str, Any]]:
        pass
