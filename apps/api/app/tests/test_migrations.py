"""Phase 10.4.2.3 — Alembic migration path tests.

Exercises both production scenarios on throwaway SQLite files:
A) fresh installation: empty DB -> upgrade head
B) existing installation: baseline schema + data -> stamp baseline -> upgrade head
Plus composite-uniqueness semantics and downgrade integrity.
The real development database is never touched.
"""

import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

BASELINE_REV = "1723619783a0"
OWNERSHIP_REV = "590ec303d797"
API_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def alembic_cfg(tmp_path, monkeypatch):
    db_path = tmp_path / "mig-test.db"
    url = f"sqlite:///{db_path}"
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", url)
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg, db_path


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _fk_actions(conn, table: str) -> dict:
    """Map from-column -> ON DELETE action for a table."""
    return {
        row["from"]: row["on_delete"]
        for row in conn.execute(f"PRAGMA foreign_key_list({table})")
    }


def _leads_columns(conn) -> list[str]:
    return [r[1] for r in conn.execute("PRAGMA table_info(leads)")]


def _seed_baseline_data(db_path: Path) -> None:
    conn = _connect(db_path)
    try:
        conn.execute(
            "INSERT INTO businesses (id, source, osm_id, name, category, city, website_status, created_at, updated_at)"
            " VALUES (1, 'openstreetmap', 'node/1', 'Seed Cafe', 'cafe', 'Vijayawada, India', 'Website listed', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO leads (id, business_id, status, created_at, updated_at) VALUES (1, 1, 'new', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO signal_definitions (id, signal_id, category, title, explanation, severity)"
            " VALUES (1, 'HTTPS_MISSING', 'security', 'Missing HTTPS', 'Site does not use HTTPS.', 'high')"
        )
        conn.execute(
            "INSERT INTO website_audits (id, lead_id, requested_url, status)"
            " VALUES (1, 1, 'http://seed.example.com', 'completed')"
        )
        conn.execute(
            "INSERT INTO detected_opportunities (id, lead_id, audit_id, signal_id, evidence, detected_at, algorithm_version)"
            " VALUES (1, 1, 1, 'HTTPS_MISSING', '{}', '2026-01-01 00:00:00', '1.0.0')"
        )
        conn.execute(
            "INSERT INTO lead_score_snapshots (id, lead_id, audit_id, score, status, algorithm_version, breakdown, config_snapshot, created_at)"
            " VALUES (1, 1, 1, 30, 'complete', '1.0.0', '{}', '{}', '2026-01-01 00:00:00')"
        )
        conn.commit()
    finally:
        conn.close()


def test_fresh_upgrade_head_creates_ownership_schema(alembic_cfg):
    cfg, db_path = alembic_cfg
    command.upgrade(cfg, "head")

    conn = _connect(db_path)
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"businesses", "leads", "website_audits", "detected_opportunities",
                "lead_score_snapshots", "signal_definitions"} <= tables
        assert "user_id" in _leads_columns(conn)
        # Composite uniqueness replaces the old global business unique.
        leads_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='leads'"
        ).fetchone()[0]
        assert "uq_leads_user_business" in leads_sql
        assert "UNIQUE (user_id, business_id)" in leads_sql
        # Cascade semantics
        assert _fk_actions(conn, "website_audits")["lead_id"] == "CASCADE"
        opp_fks = _fk_actions(conn, "detected_opportunities")
        assert opp_fks["lead_id"] == "CASCADE"
        assert opp_fks["audit_id"] == "CASCADE"
        assert opp_fks["signal_id"] == "NO ACTION"
        snap_fks = _fk_actions(conn, "lead_score_snapshots")
        assert snap_fks["lead_id"] == "CASCADE"
        assert snap_fks["audit_id"] == "SET NULL"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone()[0] == OWNERSHIP_REV
    finally:
        conn.close()


def test_existing_baseline_data_preserved_through_stamp_and_upgrade(alembic_cfg):
    cfg, db_path = alembic_cfg
    # Existing installation: schema at baseline with real rows.
    command.upgrade(cfg, BASELINE_REV)
    _seed_baseline_data(db_path)

    # Record the baseline as the current version, then apply ownership.
    command.stamp(cfg, BASELINE_REV)
    command.upgrade(cfg, "head")

    conn = _connect(db_path)
    try:
        for table, expected in [
            ("businesses", 1), ("leads", 1), ("website_audits", 1),
            ("detected_opportunities", 1), ("lead_score_snapshots", 1),
            ("signal_definitions", 1),
        ]:
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == expected, table
        # Legacy rows preserved unowned until the founder migration.
        assert conn.execute("SELECT user_id FROM leads WHERE id = 1").fetchone()[0] is None
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        # Composite uniqueness semantics after upgrade:
        conn.execute("INSERT INTO leads (business_id, user_id, status, created_at, updated_at) VALUES (1, 'user_A', 'new', '2026-01-01 00:00:00', '2026-01-01 00:00:00')")
        conn.execute("INSERT INTO leads (business_id, user_id, status, created_at, updated_at) VALUES (1, 'user_B', 'new', '2026-01-01 00:00:00', '2026-01-01 00:00:00')")
        conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO leads (business_id, user_id, status, created_at, updated_at) VALUES (1, 'user_A', 'new', '2026-01-01 00:00:00', '2026-01-01 00:00:00')")
            conn.commit()
    finally:
        conn.close()


def test_downgrade_to_baseline_restores_old_shape(alembic_cfg):
    cfg, db_path = alembic_cfg
    command.upgrade(cfg, "head")
    conn = _connect(db_path)
    conn.execute(
        "INSERT INTO businesses (id, source, osm_id, name, category, city, website_status, created_at, updated_at)"
        " VALUES (1, 'openstreetmap', 'node/9', 'Down Cafe', 'cafe', 'City', 'Unknown', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
    )
    conn.execute("INSERT INTO leads (business_id, user_id, status, created_at, updated_at) VALUES (1, 'user_A', 'new', '2026-01-01 00:00:00', '2026-01-01 00:00:00')")
    conn.commit()
    conn.close()

    command.downgrade(cfg, BASELINE_REV)

    conn = _connect(db_path)
    try:
        assert "user_id" not in _leads_columns(conn)
        assert conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 1
        assert _fk_actions(conn, "website_audits")["lead_id"] == "NO ACTION"
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO leads (business_id, status, created_at, updated_at) VALUES (1, 'new', '2026-01-01 00:00:00', '2026-01-01 00:00:00')")
            conn.commit()
    finally:
        conn.close()
