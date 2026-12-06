import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import Base
from app.models.business import BusinessModel, WebsiteStatusEnum

@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()

def test_create_business(db_session):
    business = BusinessModel(
        osm_id="node/123456",
        name="Test Cafe",
        category="cafe",
        address="MG Road, Vijayawada",
        city="Vijayawada",
        phone="+919876543210",
        website="https://testcafe.com",
        website_status=WebsiteStatusEnum.WEBSITE_LISTED.value,
        latitude=16.5062,
        longitude=80.6480
    )
    db_session.add(business)
    db_session.commit()
    db_session.refresh(business)

    assert business.id is not None
    assert business.name == "Test Cafe"
    assert business.city == "Vijayawada"
    assert business.website_status == "Website listed"

def test_business_without_website(db_session):
    business = BusinessModel(
        osm_id="node/654321",
        name="Local Bakery",
        category="bakery",
        address="Eluru Road, Vijayawada",
        city="Vijayawada",
        website_status=WebsiteStatusEnum.NO_WEBSITE_LISTED.value
    )
    db_session.add(business)
    db_session.commit()
    db_session.refresh(business)

    assert business.id is not None
    assert business.website is None
    assert business.website_status == "No website listed"
