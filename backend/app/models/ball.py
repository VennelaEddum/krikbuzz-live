"""Ball delivery ORM model."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Ball(Base):
    __tablename__ = "balls"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
        UniqueConstraint("match_id", "external_event_key", name="uq_balls_match_external_event"),
        Index("ix_balls_match_seq", "match_id", "seq"),
        Index("ix_balls_match_cycle_innings_over", "match_id", "cycle", "innings", "over_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    seq: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    innings: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_number: Mapped[int] = mapped_column(Integer, nullable=False)
    runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extras: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wicket: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    delivery_type: Mapped[str] = mapped_column(String(24), nullable=False, default="legal")  # legal, wide, no_ball, bye, leg_bye
    striker: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    non_striker: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    bowler: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    batsman_out: Mapped[str | None] = mapped_column(String(100), nullable=True)
    wicket_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    commentary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    external_event_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    match: Mapped["Match"] = relationship("Match", back_populates="balls")
