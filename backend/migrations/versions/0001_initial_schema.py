"""Initial Krikbuzz Live schema migration.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-25 00:00:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="fan"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "matches",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("team_a", sa.String(length=100), nullable=False),
        sa.Column("team_b", sa.String(length=100), nullable=False),
        sa.Column("team_a_short", sa.String(length=8), nullable=False, server_default="TMA"),
        sa.Column("team_b_short", sa.String(length=8), nullable=False, server_default="TMB"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="live"),
        sa.Column("current_innings", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("current_cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("overs_limit", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("venue", sa.String(length=150), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_matches_id", "matches", ["id"])
    op.create_index("ix_matches_status", "matches", ["status"])

    op.create_table(
        "balls",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("innings", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("ball_number", sa.Integer(), nullable=False),
        sa.Column("runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wicket", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("delivery_type", sa.String(length=24), nullable=False, server_default="legal"),
        sa.Column("striker", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("non_striker", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("bowler", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("batsman_out", sa.String(length=100), nullable=True),
        sa.Column("wicket_type", sa.String(length=40), nullable=True),
        sa.Column("commentary", sa.Text(), nullable=False, server_default=""),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
    )
    op.create_index("ix_balls_match_id", "balls", ["match_id"])
    op.create_index("ix_balls_seq", "balls", ["seq"])
    op.create_index("ix_balls_match_seq", "balls", ["match_id", "seq"])
    op.create_index("ix_balls_match_cycle_innings_over", "balls", ["match_id", "cycle", "innings", "over_number"])

    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("innings", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("bucket", sa.String(length=16), nullable=False),
        sa.Column("points", sa.Integer(), nullable=True),
        sa.Column("actual_runs", sa.Integer(), nullable=True),
        sa.Column("actual_bucket", sa.String(length=16), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "match_id", "cycle", "innings", "over_number",
            name="uq_predictions_user_match_cycle_over",
        ),
    )
    op.create_index("ix_predictions_user_id", "predictions", ["user_id"])
    op.create_index("ix_predictions_match_id", "predictions", ["match_id"])
    op.create_index("ix_predictions_match_cycle_innings_over", "predictions", ["match_id", "cycle", "innings", "over_number"])
    op.create_index("ix_predictions_user_match", "predictions", ["user_id", "match_id"])

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("moderation_status", sa.String(length=24), nullable=False, server_default="approved"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_chat_messages_user_id", "chat_messages", ["user_id"])
    op.create_index("ix_chat_messages_match_id", "chat_messages", ["match_id"])
    op.create_index("ix_chat_messages_moderation_status", "chat_messages", ["moderation_status"])
    op.create_index("ix_chat_match_created", "chat_messages", ["match_id", "created_at"])


def downgrade() -> None:
    op.drop_table("chat_messages")
    op.drop_table("predictions")
    op.drop_table("balls")
    op.drop_table("matches")
    op.drop_table("users")
