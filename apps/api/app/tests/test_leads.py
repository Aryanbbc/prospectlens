import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_save_valid_lead():
    business_data = {
        "osm_id": "node/1",
        "name": "Cafe A",
        "category": "cafe",
        "city": "Vijayawada",
        "source": "openstreetmap"
    }
    response = client.post("/api/v1/leads", json={"business": business_data, "status": "new", "notes": "test note"})
    assert response.status_code == 201
    data = response.json()
    assert data["business"]["name"] == "Cafe A"
    assert data["status"] == "new"
    assert data["notes"] == "test note"

def test_save_business_without_website():
    business_data = {
        "osm_id": "node/2",
        "name": "Bakery B",
        "category": "bakery",
        "city": "Vijayawada",
        "website_status": "No website listed"
    }
    response = client.post("/api/v1/leads", json={"business": business_data})
    assert response.status_code == 201
    data = response.json()
    assert data["business"]["website_status"] == "No website listed"

def test_prevent_duplicate_lead():
    business_data = {
        "osm_id": "node/3",
        "name": "Cafe C",
        "category": "cafe",
        "city": "Vijayawada"
    }
    client.post("/api/v1/leads", json={"business": business_data})
    response = client.post("/api/v1/leads", json={"business": business_data})
    assert response.status_code == 409

def test_list_and_filter_leads():
    client.post("/api/v1/leads", json={"business": {"osm_id": "node/4", "name": "Cafe D", "category": "cafe", "city": "Vijayawada"}, "status": "new"})
    client.post("/api/v1/leads", json={"business": {"osm_id": "node/5", "name": "Cafe E", "category": "cafe", "city": "Vijayawada"}, "status": "contacted"})

    response = client.get("/api/v1/leads")
    assert response.status_code == 200
    assert len(response.json()) >= 2

    response = client.get("/api/v1/leads?status=contacted")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["status"] == "contacted"

def test_get_update_delete_lead():
    create_resp = client.post("/api/v1/leads", json={"business": {"osm_id": "node/6", "name": "Cafe F", "category": "cafe", "city": "Vijayawada"}, "status": "new"})
    lead_id = create_resp.json()["id"]

    response = client.get(f"/api/v1/leads/{lead_id}")
    assert response.status_code == 200
    assert response.json()["id"] == lead_id

    response = client.patch(f"/api/v1/leads/{lead_id}", json={"status": "contacted", "notes": "called"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "contacted"
    assert data["notes"] == "called"

    response = client.delete(f"/api/v1/leads/{lead_id}")
    assert response.status_code == 200

    response = client.get(f"/api/v1/leads/{lead_id}")
    assert response.status_code == 404

def test_invalid_status():
    response = client.post("/api/v1/leads", json={"business": {"osm_id": "node/7", "name": "Cafe G", "category": "cafe", "city": "Vijayawada"}, "status": "invalid"})
    assert response.status_code == 422
