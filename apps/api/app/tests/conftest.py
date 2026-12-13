import os
os.environ["DATABASE_URL"] = "sqlite:///test_prospectlens.db"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db, engine
from app.main import app

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

@pytest.fixture(autouse=True)
def override_db_dependency(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()

@pytest.fixture(autouse=True)
def seed_signals(setup_db, db_session):
    from app.services.intelligence import intelligence_service
    intelligence_service.seed_signal_definitions(db_session)
    yield

@pytest.fixture(autouse=True)
def override_auth_dependency(request):
    """Run business-logic tests authenticated as a fixed test user.

    Tests marked ``real_auth`` skip this override and exercise the real
    Clerk verifier (see test_auth_security.py). Authentication is never
    disabled app-wide; the override is per-test and dependency-scoped.
    """
    if request.node.get_closest_marker("real_auth"):
        yield
        return
    from app.core.security import get_current_user_id

    app.dependency_overrides[get_current_user_id] = lambda: "test-user"
    yield
    app.dependency_overrides.pop(get_current_user_id, None)


@pytest.fixture
def sample_business_db(db_session):
    from app.models.business import BusinessModel
    from app.models.lead import LeadModel
    """Create a sample business and lead in the test database."""
    biz = BusinessModel(
        source="openstreetmap",
        osm_id="node/8888",
        name="Test Cafe",
        category="cafe",
        city="Test City",
        website="http://example.com",
    )
    db_session.add(biz)
    db_session.commit()

    lead = LeadModel(business_id=biz.id, user_id="test-user")
    db_session.add(lead)
    db_session.commit()
    return lead
