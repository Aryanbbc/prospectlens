import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import httpx
from fastapi.testclient import TestClient
from app.main import app
from app.services.discovery import discovery_service
from app.schemas.business import WebsiteStatus
from app.providers import OSMProvider, ProviderTimeoutError, ProviderRateLimitError, ProviderError
from app.core.config import settings

client = TestClient(app)

def test_api_search_success():
    mock_response_get = MagicMock()
    mock_response_get.json.return_value = [{"boundingbox": ["16.43", "16.59", "80.55", "80.73"]}]
    mock_response_get.raise_for_status = lambda: None

    mock_response_post = MagicMock()
    mock_response_post.headers = {"content-type": "application/json"}
    mock_response_post.json.return_value = {
        "elements": [
            {
                "type": "node",
                "id": 1,
                "lat": 16.5,
                "lon": 80.6,
                "tags": {"name": "Vijayawada Cafe", "amenity": "cafe", "website": "https://vjcafe.com"}
            }
        ]
    }
    mock_response_post.raise_for_status = lambda: None

    mock_client = AsyncMock()
    mock_client.get.return_value = mock_response_get
    mock_client.post.return_value = mock_response_post
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_client):
        discovery_service.provider.clear_cache()
        response = client.get("/api/v1/discovery/search?city=Vijayawada&category=cafe&limit=10")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "Vijayawada Cafe"

def test_api_search_with_api_key():
    # Patch settings to include an API key
    with patch("app.providers.osm.settings.OVERPASS_API_KEY", "test-key-123"):
        provider = OSMProvider()
        assert provider.headers.get("X-API-Key") == "test-key-123"

def test_discovery_html_error_200():
    async def run():
        mock_response_get = MagicMock()
        mock_response_get.json.return_value = [{"boundingbox": ["16.43", "16.59", "80.55", "80.73"]}]
        mock_response_get.raise_for_status = lambda: None

        mock_response_post = MagicMock()
        mock_response_post.status_code = 200
        mock_response_post.headers = {"content-type": "text/html"}
        mock_response_post.text = "<html>Error</html>"

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response_get
        mock_client.post.return_value = mock_response_post
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None

        provider = OSMProvider()
        with patch("httpx.AsyncClient", return_value=mock_client):
            with pytest.raises(ProviderError, match="invalid HTML"):
                await provider.search("cafe", "Vijayawada", 10)

    asyncio.run(run())

def test_discovery_http_401():
    async def run():
        mock_response_get = MagicMock()
        mock_response_get.json.return_value = [{"boundingbox": ["16.43", "16.59", "80.55", "80.73"]}]
        mock_response_get.raise_for_status = lambda: None

        mock_response_post = MagicMock()
        mock_response_post.status_code = 401
        
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response_get
        mock_client.post.return_value = mock_response_post
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None

        provider = OSMProvider()
        with patch("httpx.AsyncClient", return_value=mock_client):
            with pytest.raises(ProviderError, match="401"):
                await provider.search("cafe", "Vijayawada", 10)

    asyncio.run(run())

def test_discovery_cache_behavior():
    async def run():
        mock_response_get = MagicMock()
        mock_response_get.json.return_value = [{"boundingbox": ["16.43", "16.59", "80.55", "80.73"]}]
        mock_response_get.raise_for_status = lambda: None

        mock_response_post = MagicMock()
        mock_response_post.headers = {"content-type": "application/json"}
        mock_response_post.json.return_value = {"elements": []}
        mock_response_post.raise_for_status = lambda: None

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response_get
        mock_client.post.return_value = mock_response_post
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None

        provider = OSMProvider()
        with patch("httpx.AsyncClient", return_value=mock_client):
            provider.clear_cache()
            await provider.search("cafe", "Vijayawada", 10)
            
            mock_client.post.reset_mock()
            await provider.search("cafe", "Vijayawada", 10)
            mock_client.post.assert_not_called()

    asyncio.run(run())

def test_discovery_overpass_runtime_error():
    async def run():
        mock_response_get = MagicMock()
        mock_response_get.json.return_value = [{"boundingbox": ["16.43", "16.59", "80.55", "80.73"]}]
        mock_response_get.raise_for_status = lambda: None

        mock_response_post = MagicMock()
        mock_response_post.headers = {"content-type": "application/json"}
        mock_response_post.json.return_value = {
            "remark": "runtime error: Query timed out."
        }
        mock_response_post.raise_for_status = lambda: None

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response_get
        mock_client.post.return_value = mock_response_post
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None

        provider = OSMProvider()
        with patch("httpx.AsyncClient", return_value=mock_client):
            with pytest.raises(ProviderTimeoutError):
                await provider.search("cafe", "Vijayawada", 10)

    asyncio.run(run())
