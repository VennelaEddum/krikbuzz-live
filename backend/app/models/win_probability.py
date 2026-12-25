"""Win probability snapshot ORM model."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WinProbabilitySnapshot(Base):
    __tablename__ = "win_probability_snapshots"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_win_prob_match_seq"),
        Index("ix_win_prob_match_cycle_seq", "match_id", "cycle", "seq"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    seq: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    innings: Mapped[int] = mapped_column(Integer, nullable=False)
    overs: Mapped[str] = mapped_column(String(12), nullable=False, default="0.0")
    team_a_prob: Mapped[float] = mapped_column(Float, nullable=False)
    team_b_prob: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    factors_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    model_type: Mapped[str] = mapped_column(String(40), nullable=False, default="deterministic_baseline")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
