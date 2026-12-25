"""Fantasy cricket ORM models: teams, playing XI selections, and deduplicated point events."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FantasyTeam(Base):
    __tablename__ = "fantasy_teams"
    __table_args__ = (
        UniqueConstraint("user_id", "match_id", "cycle", name="uq_fantasy_team_user_match_cycle"),
        Index("ix_fantasy_team_match_cycle", "match_id", "cycle"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    team_name: Mapped[str] = mapped_column(String(80), nullable=False)
    captain_name: Mapped[str] = mapped_column(String(100), nullable=False)
    vice_captain_name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_demo_scoring: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    total_points: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    players: Mapped[list["FantasyTeamPlayer"]] = relationship(
        "FantasyTeamPlayer", back_populates="fantasy_team", cascade="all, delete-orphan"
    )


class FantasyTeamPlayer(Base):
    __tablename__ = "fantasy_team_players"
    __table_args__ = (
        UniqueConstraint("fantasy_team_id", "player_name", name="uq_fantasy_player_team_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fantasy_team_id: Mapped[int] = mapped_column(Integer, ForeignKey("fantasy_teams.id", ondelete="CASCADE"), nullable=False, index=True)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False, default="all_rounder")
    is_captain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_vice_captain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    fantasy_team: Mapped["FantasyTeam"] = relationship("FantasyTeam", back_populates="players")


class FantasyPoints(Base):
    """Per-ball, per-player fantasy point ledger preventing duplicate awards on replay."""

    __tablename__ = "fantasy_points"
    __table_args__ = (
        UniqueConstraint("match_id", "ball_seq", "player_name", "event_type", name="uq_fantasy_pts_dedup"),
        Index("ix_fantasy_pts_match_cycle_player", "match_id", "cycle", "player_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ball_seq: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    points: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
