"""Krikbuzz Live 2.0 feature tables migration (backward-compatible).

Revision ID: 0002_v2_features
Revises: 0001_initial_schema
Create Date: 2026-12-25 14:35:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_v2_features"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "win_probability_snapshots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("innings", sa.Integer(), nullable=False),
        sa.Column("overs", sa.String(length=12), nullable=False, server_default="0.0"),
        sa.Column("team_a_prob", sa.Float(), nullable=False),
        sa.Column("team_b_prob", sa.Float(), nullable=False),
        sa.Column("uncertainty", sa.Float(), nullable=False, server_default="20.0"),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("factors_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("model_type", sa.String(length=40), nullable=False, server_default="deterministic_baseline"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "seq", name="uq_win_prob_match_seq"),
    )
    op.create_index("ix_win_prob_match_cycle_seq", "win_probability_snapshots", ["match_id", "cycle", "seq"])

    op.create_table(
        "player_statistics",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("player_key", sa.String(length=80), nullable=False),
        sa.Column("player_name", sa.String(length=100), nullable=False),
        sa.Column("team", sa.String(length=100), nullable=False),
        sa.Column("is_demo_data", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("balls_faced", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fours", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sixes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dot_balls_faced", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("times_out", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("legal_balls_bowled", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("runs_conceded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wickets", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("maidens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dot_balls_bowled", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wides", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("no_balls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "cycle", "player_key", name="uq_player_stats_match_cycle_key"),
    )
    op.create_index("ix_player_stats_match_cycle", "player_statistics", ["match_id", "cycle"])

    op.create_table(
        "fantasy_teams",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("team_name", sa.String(length=80), nullable=False),
        sa.Column("captain_name", sa.String(length=100), nullable=False),
        sa.Column("vice_captain_name", sa.String(length=100), nullable=False),
        sa.Column("is_demo_scoring", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("total_points", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "match_id", "cycle", name="uq_fantasy_team_user_match_cycle"),
    )
    op.create_index("ix_fantasy_team_match_cycle", "fantasy_teams", ["match_id", "cycle"])

    op.create_table(
        "fantasy_team_players",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("fantasy_team_id", sa.Integer(), nullable=False),
        sa.Column("player_name", sa.String(length=100), nullable=False),
        sa.Column("team", sa.String(length=100), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False, server_default="all_rounder"),
        sa.Column("is_captain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_vice_captain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["fantasy_team_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("fantasy_team_id", "player_name", name="uq_fantasy_player_team_name"),
    )

    op.create_table(
        "fantasy_points",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("ball_seq", sa.Integer(), nullable=False),
        sa.Column("player_name", sa.String(length=100), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("points", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "ball_seq", "player_name", "event_type", name="uq_fantasy_pts_dedup"),
    )
    op.create_index("ix_fantasy_pts_match_cycle_player", "fantasy_points", ["match_id", "cycle", "player_name"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("event_key", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "event_key", name="uq_notifications_match_event_key"),
    )
    op.create_index("ix_notifications_match_created", "notifications", ["match_id", "created_at"])

    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("wickets", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("milestones", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("boundaries", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("over_summaries", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("innings_complete", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("match_complete", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("browser_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "notification_reads",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("notification_id", sa.Integer(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["notification_id"], ["notifications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "notification_id", name="uq_notification_read_user_notif"),
    )

    op.create_table(
        "match_summaries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("summary_type", sa.String(length=32), nullable=False),
        sa.Column("innings", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("over_number", sa.Integer(), nullable=False, server_default="-1"),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("narrative", sa.Text(), nullable=False),
        sa.Column("facts_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("is_ai_generated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="deterministic_fallback"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "match_id", "cycle", "summary_type", "innings", "over_number",
            name="uq_match_summary_unique_scope",
        ),
    )

    op.create_table(
        "fan_polls",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("poll_type", sa.String(length=32), nullable=False, server_default="custom"),
        sa.Column("question", sa.String(length=240), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("close_at_innings", sa.Integer(), nullable=True),
        sa.Column("close_at_over", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "fan_poll_options",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("poll_id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("vote_count", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["poll_id"], ["fan_polls.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("poll_id", "label", name="uq_poll_option_label"),
    )

    op.create_table(
        "fan_poll_votes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("poll_id", sa.Integer(), nullable=False),
        sa.Column("option_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["option_id"], ["fan_poll_options.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["poll_id"], ["fan_polls.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("poll_id", "user_id", name="uq_poll_vote_unique_user"),
    )


def downgrade() -> None:
    op.drop_table("fan_poll_votes")
    op.drop_table("fan_poll_options")
    op.drop_table("fan_polls")
    op.drop_table("match_summaries")
    op.drop_table("notification_reads")
    op.drop_table("notification_preferences")
    op.drop_table("notifications")
    op.drop_table("fantasy_points")
    op.drop_table("fantasy_team_players")
    op.drop_table("fantasy_teams")
    op.drop_table("player_statistics")
    op.drop_table("win_probability_snapshots")
