"""lead ownership and cascades

Revision ID: 590ec303d797
Revises: 1723619783a0
Create Date: 2026-12-12

Adds ``leads.user_id`` (Clerk subject, nullable until the founder
migration), replaces the global ``UNIQUE(business_id)`` on leads with
``UNIQUE(user_id, business_id)``, and gives child-table foreign keys
explicit names + delete behaviour:

- website_audits.lead_id            -> CASCADE  (audits die with their lead)
- detected_opportunities.lead_id    -> CASCADE
- detected_opportunities.audit_id   -> CASCADE  (opportunities belong to an audit)
- lead_score_snapshots.lead_id      -> CASCADE
- lead_score_snapshots.audit_id     -> SET NULL (preserve score history if an
                                                 audit is ever deleted alone)

The pre-ownership schema has unnamed foreign keys (created by create_all),
which Alembic batch mode cannot drop on SQLite. The child tables are
therefore rebuilt explicitly (create-new / copy / drop / rename, indexes
reflected and recreated), which is deterministic on SQLite and equally
valid on PostgreSQL. The shared businesses catalog is not touched.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '590ec303d797'
down_revision: Union[str, Sequence[str], None] = '1723619783a0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _rebuild_table(table_name: str, columns: list, constraints: list) -> None:
    """Rebuild ``table_name`` with the given columns/constraints, preserving
    all rows and recreating every pre-existing index by its reflected name."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    indexes = inspector.get_indexes(table_name)

    new_name = f"{table_name}_new"
    op.create_table(new_name, *columns, *constraints)
    column_names = [c.name for c in columns if isinstance(c, sa.Column)]
    cols_sql = ", ".join(column_names)
    op.execute(f"INSERT INTO {new_name} ({cols_sql}) SELECT {cols_sql} FROM {table_name}")
    op.drop_table(table_name)
    op.rename_table(new_name, table_name)
    for idx in indexes:
        op.create_index(
            idx["name"],
            table_name,
            idx["column_names"],
            unique=idx["unique"],
        )


def _website_audits_columns():
    return [
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("requested_url", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("error_category", sa.String(), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("is_reachable", sa.Boolean(), nullable=True),
        sa.Column("response_time_ms", sa.Float(), nullable=True),
        sa.Column("response_size_bytes", sa.Integer(), nullable=True),
        sa.Column("content_type", sa.String(), nullable=True),
        sa.Column("is_https", sa.Boolean(), nullable=True),
        sa.Column("tls_verification_status", sa.Boolean(), nullable=True),
        sa.Column("page_title", sa.String(), nullable=True),
        sa.Column("meta_description", sa.Text(), nullable=True),
        sa.Column("has_viewport_tag", sa.Boolean(), nullable=True),
        sa.Column("tel_link_count", sa.Integer(), nullable=True),
        sa.Column("mailto_link_count", sa.Integer(), nullable=True),
        sa.Column("image_count", sa.Integer(), nullable=True),
        sa.Column("images_with_alt_count", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    ]


def _opportunities_columns():
    return [
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("audit_id", sa.Integer(), nullable=False),
        sa.Column("signal_id", sa.String(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=True),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
        sa.Column("algorithm_version", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    ]


def _snapshots_columns():
    return [
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("audit_id", sa.Integer(), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("algorithm_version", sa.String(), nullable=False),
        sa.Column("breakdown", sa.JSON(), nullable=False),
        sa.Column("config_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    ]


# (table, column, referred_table, referred_column, new_name, ondelete)
_FK_SWAPS_UPGRADE = [
    ("website_audits", "lead_id", "leads", "id", "fk_website_audits_lead_id", "CASCADE"),
    ("detected_opportunities", "lead_id", "leads", "id", "fk_detected_opportunities_lead_id", "CASCADE"),
    ("detected_opportunities", "audit_id", "website_audits", "id", "fk_detected_opportunities_audit_id", "CASCADE"),
    ("lead_score_snapshots", "lead_id", "leads", "id", "fk_lead_score_snapshots_lead_id", "CASCADE"),
    ("lead_score_snapshots", "audit_id", "website_audits", "id", "fk_lead_score_snapshots_audit_id", "SET NULL"),
]


def _swap_fk(table, column, referred_table, referred_column, new_name, ondelete):
    """Replace the FK on (table.column) with a named one. PostgreSQL path:
    the existing constraint is found by reflection (auto-named at baseline)
    and dropped by its real name, then recreated with the delete action."""
    inspector = sa.inspect(op.get_bind())
    for fk in inspector.get_foreign_keys(table):
        if fk["constrained_columns"] == [column] and fk["referred_table"] == referred_table:
            op.drop_constraint(fk["name"], table, type_="foreignkey")
            break
    op.create_foreign_key(
        new_name, table, referred_table, [column], [referred_column],
        ondelete=ondelete,
    )


def _leads_upgrade():
    with op.batch_alter_table("leads", schema=None) as batch_op:
        batch_op.add_column(sa.Column("user_id", sa.String(length=128), nullable=True))
        batch_op.drop_index(batch_op.f("ix_leads_business_id"))
        batch_op.create_index(batch_op.f("ix_leads_business_id"), ["business_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_leads_user_id"), ["user_id"], unique=False)
        batch_op.create_unique_constraint("uq_leads_user_business", ["user_id", "business_id"])


def _leads_downgrade():
    with op.batch_alter_table("leads", schema=None) as batch_op:
        batch_op.drop_constraint("uq_leads_user_business", type_="unique")
        batch_op.drop_index(batch_op.f("ix_leads_user_id"))
        batch_op.drop_index(batch_op.f("ix_leads_business_id"))
        batch_op.create_index(batch_op.f("ix_leads_business_id"), ["business_id"], unique=True)
        batch_op.drop_column("user_id")


def upgrade() -> None:
    dialect = op.get_bind().dialect.name
    _leads_upgrade()

    if dialect == "sqlite":
        # Proven rebuild path (see module docstring).
        _rebuild_table(
            "website_audits",
            _website_audits_columns(),
            [
                sa.ForeignKeyConstraint(
                    ["lead_id"], ["leads.id"],
                    ondelete="CASCADE", name="fk_website_audits_lead_id",
                ),
            ],
        )
        _rebuild_table(
            "detected_opportunities",
            _opportunities_columns(),
            [
                sa.ForeignKeyConstraint(
                    ["lead_id"], ["leads.id"],
                    ondelete="CASCADE", name="fk_detected_opportunities_lead_id",
                ),
                sa.ForeignKeyConstraint(
                    ["audit_id"], ["website_audits.id"],
                    ondelete="CASCADE", name="fk_detected_opportunities_audit_id",
                ),
                sa.ForeignKeyConstraint(
                    ["signal_id"], ["signal_definitions.signal_id"],
                    name="fk_detected_opportunities_signal_id",
                ),
                sa.UniqueConstraint("audit_id", "signal_id", name="_audit_signal_uc"),
            ],
        )
        _rebuild_table(
            "lead_score_snapshots",
            _snapshots_columns(),
            [
                sa.ForeignKeyConstraint(
                    ["lead_id"], ["leads.id"],
                    ondelete="CASCADE", name="fk_lead_score_snapshots_lead_id",
                ),
                sa.ForeignKeyConstraint(
                    ["audit_id"], ["website_audits.id"],
                    ondelete="SET NULL", name="fk_lead_score_snapshots_audit_id",
                ),
                sa.UniqueConstraint("audit_id", "algorithm_version", name="_audit_algo_uc"),
            ],
        )
    else:
        # PostgreSQL: plain ALTERs via reflective FK swap (no table drops,
        # so dependent objects never block the migration).
        for table, column, ref_table, ref_column, new_name, ondelete in _FK_SWAPS_UPGRADE:
            _swap_fk(table, column, ref_table, ref_column, new_name, ondelete)


def downgrade() -> None:
    dialect = op.get_bind().dialect.name

    if dialect == "sqlite":
        _rebuild_table(
            "lead_score_snapshots",
            _snapshots_columns(),
            [
                sa.ForeignKeyConstraint(
                    ["lead_id"], ["leads.id"],
                    name="fk_lead_score_snapshots_lead_id",
                ),
                sa.ForeignKeyConstraint(
                    ["audit_id"], ["website_audits.id"],
                    name="fk_lead_score_snapshots_audit_id",
                ),
                sa.UniqueConstraint("audit_id", "algorithm_version", name="_audit_algo_uc"),
            ],
        )
        _rebuild_table(
            "detected_opportunities",
            _opportunities_columns(),
            [
                sa.ForeignKeyConstraint(
                    ["lead_id"], ["leads.id"],
                    name="fk_detected_opportunities_lead_id",
                ),
                sa.ForeignKeyConstraint(
                    ["audit_id"], ["website_audits.id"],
                    name="fk_detected_opportunities_audit_id",
                ),
                sa.ForeignKeyConstraint(
                    ["signal_id"], ["signal_definitions.signal_id"],
                    name="fk_detected_opportunities_signal_id",
                ),
                sa.UniqueConstraint("audit_id", "signal_id", name="_audit_signal_uc"),
            ],
        )
        _rebuild_table(
            "website_audits",
            _website_audits_columns(),
            [
                sa.ForeignKeyConstraint(
                    ["lead_id"], ["leads.id"],
                    name="fk_website_audits_lead_id",
                ),
            ],
        )
    else:
        for table, column, ref_table, ref_column, new_name, _ondelete in reversed(_FK_SWAPS_UPGRADE):
            _swap_fk(table, column, ref_table, ref_column, new_name, None)

    _leads_downgrade()
