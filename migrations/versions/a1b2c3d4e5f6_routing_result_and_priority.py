"""Routing result and priority: rebuild ticket, drop customer.

The old ticket table held the blended confidence fields, urgency and Postgres enum types.
The routing result replaces them. Existing rows are demo data and are not carried over.

Revision ID: a1b2c3d4e5f6
Revises: f700abe46dbd
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "f700abe46dbd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_ENUMS = ("plantype", "urgency", "issuetype", "routingdecision", "status")


def upgrade() -> None:
    op.drop_table("ticket")
    op.drop_table("customer")
    for name in OLD_ENUMS:
        op.execute(f"DROP TYPE IF EXISTS {name}")

    op.create_table(
        "ticket",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("subject", sa.String(), nullable=False),
        sa.Column("content", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("priority", sa.String(), nullable=True),
        sa.Column("issue_type", sa.String(), nullable=True),
        sa.Column("wants_human", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("route", sa.String(), nullable=True),
        sa.Column("reason", sa.String(), nullable=True),
        sa.Column("match_strength", sa.String(), nullable=True),
        sa.Column("top_score", sa.Float(), nullable=True),
        sa.Column("score_kind", sa.String(), nullable=True),
        sa.Column("verdict", sa.String(), nullable=True),
        sa.Column("sources", sa.JSON(), nullable=True),
        sa.Column("draft_response", sa.String(), nullable=True),
        sa.Column("blocked_reason", sa.String(), nullable=True),
        sa.Column("blocked_category", sa.String(), nullable=True),
        sa.Column("error", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_ticket_status", "ticket", ["status"])
    op.create_index("ix_ticket_route", "ticket", ["route"])


def downgrade() -> None:
    raise NotImplementedError("The old ticket schema is not restored.")
