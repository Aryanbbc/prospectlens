import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "ProspectLens"
    assert data["status"] == "running"

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "prospectlens-api"

def test_metadata():
    response = client.get("/api/v1/meta")
    assert response.status_code == 200
    data = response.json()
    assert data["product"] == "ProspectLens"
    assert "openstreetmap" in data["discovery_providers"]
