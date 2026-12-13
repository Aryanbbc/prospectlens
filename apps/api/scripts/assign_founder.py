#!/usr/bin/env python3
"""Assign legacy (NULL-owner) leads to the founder's Clerk user ID.

Phase 10.4.2.5 tooling. This is the ONLY supported way to activate
ownership on pre-existing rows: the ownership schema migration adds
``leads.user_id`` as NULL, and this script backfills it from the
founder's verified Clerk subject (`sub`).

Safety properties:
- Explicit database target (--database-url or ALEMBIC_DATABASE_URL /
  DATABASE_URL env); explicit --user-id is REQUIRED (no default).
- Dry-run by default: nothing is written unless --execute is given.
- Aborts if any lead already has a DIFFERENT non-null owner — existing
  ownership is never silently reassigned.
- Idempotent: re-running assigns 0 additional rows once complete.
- Single transaction: UPDATE ... WHERE user_id IS NULL, verified by
  rowcount before commit.
- For SQLite targets, --backup PATH creates a verified backup copy
  (sqlite3 backup API) before any write.

Examples:
  # Report only:
  python scripts/assign_founder.py --user-id user_2abc... --database-url sqlite:///./prospectlens.db
  # Apply:
  python scripts/assign_founder.py --user-id user_2abc... --execute --backup /path/pre-assign-backup.db
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys


def resolve_database_url(arg_value: str | None) -> str:
    url = (
        arg_value
        or os.environ.get("ALEMBIC_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
        or "sqlite:///./prospectlens.db"
    )
    return url.strip()


def _sqlite_backup_if_applicable(url: str, backup_path: str | None) -> None:
    if not backup_path:
        return
    if not url.startswith("sqlite:////") and not url.startswith("sqlite:///"):
        print(
            "WARNING: --backup only creates file backups for SQLite targets; "
            "for PostgreSQL ensure a snapshot/PITR backup exists before applying.",
            file=sys.stderr,
        )
        return
    source_path = url[len("sqlite:///") :]
    if source_path.startswith("/"):
        source_path = "/" + source_path.lstrip("/")
    src = sqlite3.connect(source_path)
    try:
        dst = sqlite3.connect(backup_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
        check = sqlite3.connect(backup_path)
        try:
            integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            check.close()
        print(f"Backup written: {backup_path} (integrity: {integrity})")
    finally:
        src.close()


def assign_founder(database_url: str, founder_user_id: str, execute: bool) -> int:
    """Run the assignment. Returns a process exit code (0 = ok)."""
    from sqlalchemy import create_engine, text

    if not founder_user_id or not founder_user_id.strip():
        print("ERROR: --user-id must be a non-empty Clerk subject.", file=sys.stderr)
        return 2
    founder_user_id = founder_user_id.strip()

    engine = create_engine(database_url)
    with engine.connect() as conn:
        inspector_tables = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table'")
            if database_url.startswith("sqlite")
            else text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema='public'"
            )
        ).fetchall()
        table_names = {row[0] for row in inspector_tables}
        if "leads" not in table_names:
            print("ERROR: leads table not found — wrong database target?", file=sys.stderr)
            return 2

        if database_url.startswith("sqlite"):
            # PRAGMA table_info rows: (cid, name, type, notnull, dflt, pk)
            column_names = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(leads)")).fetchall()
            }
        else:
            column_names = {
                row[0]
                for row in conn.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name='leads'"
                    )
                ).fetchall()
            }
        if "user_id" not in column_names:
            print(
                "ERROR: leads.user_id does not exist — run "
                "`alembic upgrade head` (after stamping baseline on legacy DBs) first.",
                file=sys.stderr,
            )
            return 2

        null_count = conn.execute(
            text("SELECT COUNT(*) FROM leads WHERE user_id IS NULL")
        ).scalar()
        owners = conn.execute(
            text(
                "SELECT user_id, COUNT(*) FROM leads "
                "WHERE user_id IS NOT NULL GROUP BY user_id"
            )
        ).fetchall()
        unexpected = [(owner, n) for owner, n in owners if owner != founder_user_id]
        already = sum(n for owner, n in owners if owner == founder_user_id)

        print(f"Database: {database_url}")
        print(f"Leads with NULL owner (eligible): {null_count}")
        print(f"Leads already owned by founder: {already}")
        if unexpected:
            for owner, n in unexpected:
                print(f"ERROR: {n} lead(s) already owned by a different user ({owner!r}).", file=sys.stderr)
            print(
                "Refusing to continue: existing ownership is never silently "
                "reassigned. Investigate before proceeding.",
                file=sys.stderr,
            )
            return 3

        if null_count == 0:
            print("Nothing to assign (idempotent no-op).")
            return 0

        if not execute:
            print(
                f"DRY RUN: would assign {null_count} lead(s) to the supplied "
                "user ID. Re-run with --execute to apply."
            )
            return 0

        result = conn.execute(
            text("UPDATE leads SET user_id = :uid WHERE user_id IS NULL"),
            {"uid": founder_user_id},
        )
        if result.rowcount != null_count:
            conn.rollback()
            print(
                f"ERROR: rowcount {result.rowcount} != expected {null_count}; rolled back.",
                file=sys.stderr,
            )
            return 4
        conn.commit()

        remaining = conn.execute(
            text("SELECT COUNT(*) FROM leads WHERE user_id IS NULL")
        ).scalar()
        if remaining != 0:
            print(f"ERROR: {remaining} NULL-owner leads remain after commit.", file=sys.stderr)
            return 4
        print(f"Assigned {null_count} lead(s) successfully.")
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--user-id",
        required=True,
        help="Verified Clerk subject (sub) of the founder in the TARGET instance. Required; no default.",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="SQLAlchemy URL. Defaults to ALEMBIC_DATABASE_URL, then DATABASE_URL, then sqlite:///./prospectlens.db.",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Apply the assignment. Without this flag the script is a dry run.",
    )
    parser.add_argument(
        "--backup",
        default=None,
        help="Optional SQLite backup file path to create (and verify) before applying.",
    )
    args = parser.parse_args(argv)

    url = resolve_database_url(args.database_url)
    if args.execute and args.backup:
        _sqlite_backup_if_applicable(url, args.backup)
    return assign_founder(url, args.user_id, execute=args.execute)


if __name__ == "__main__":
    raise SystemExit(main())
