"""Derived player match statistics ORM model."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PlayerStatistics(Base):
    __tablename__ = "player_statistics"
    __table_args__ = (
        UniqueConstraint("match_id", "cycle", "player_key", name="uq_player_stats_match_cycle_key"),
        Index("ix_player_stats_match_cycle", "match_id", "cycle"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    player_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team: Mapped[str] = mapped_column(String(100), nullable=False)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    balls_faced: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fours: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sixes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dot_balls_faced: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    times_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    legal_balls_bowled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    runs_conceded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wickets: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    maidens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dot_balls_bowled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wides: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    no_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
