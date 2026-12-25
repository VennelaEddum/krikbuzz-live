"""Additive external cricket data provider columns (backward-compatible).

Revision ID: 0003_external_providers
Revises: 0002_v2_features
Create Date: 2026-12-25 16:20:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_external_providers"
down_revision: Union[str, None] = "0002_v2_features"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("matches", sa.Column("provider", sa.String(length=32), nullable=False, server_default="demo"))
    op.add_column("matches", sa.Column("external_match_id", sa.String(length=128), nullable=True))
    op.add_column("matches", sa.Column("match_format", sa.String(length=16), nullable=False, server_default="t20"))
    op.add_column("matches", sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=True))
    op.add_column("matches", sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("matches", sa.Column("sync_status", sa.String(length=32), nullable=False, server_default="demo"))
    op.add_column("matches", sa.Column("has_ball_by_ball", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("matches", sa.Column("data_delay_note", sa.String(length=240), nullable=True))
    op.add_column("matches", sa.Column("external_snapshot_json", sa.Text(), nullable=True))

    op.create_index("ix_matches_provider", "matches", ["provider"])
    op.create_index("ix_matches_external_match_id", "matches", ["external_match_id"])
    op.create_index("ix_matches_provider_external", "matches", ["provider", "external_match_id"])

    op.add_column("balls", sa.Column("external_event_key", sa.String(length=120), nullable=True))
    with op.batch_alter_table("balls") as batch_op:
        batch_op.create_unique_constraint(
            "uq_balls_match_external_event",
            ["match_id", "external_event_key"],
        )


def downgrade() -> None:
    with op.batch_alter_table("balls") as batch_op:
        batch_op.drop_constraint("uq_balls_match_external_event", type_="unique")
    op.drop_column("balls", "external_event_key")

    op.drop_index("ix_matches_provider_external", table_name="matches")
    op.drop_index("ix_matches_external_match_id", table_name="matches")
    op.drop_index("ix_matches_provider", table_name="matches")

    op.drop_column("matches", "external_snapshot_json")
    op.drop_column("matches", "data_delay_note")
    op.drop_column("matches", "has_ball_by_ball")
    op.drop_column("matches", "sync_status")
    op.drop_column("matches", "last_synced_at")
    op.drop_column("matches", "scheduled_start")
    op.drop_column("matches", "match_format")
    op.drop_column("matches", "external_match_id")
    op.drop_column("matches", "provider")
