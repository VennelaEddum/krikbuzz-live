"""Prediction ORM model."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint("user_id", "match_id", "cycle", "innings", "over_number", name="uq_predictions_user_match_cycle_over"),
        Index("ix_predictions_match_cycle_innings_over", "match_id", "cycle", "innings", "over_number"),
        Index("ix_predictions_user_match", "user_id", "match_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    innings: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    bucket: Mapped[str] = mapped_column(String(16), nullable=False)  # "0-5", "6-10", "11+"
    points: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    actual_runs: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    actual_bucket: Mapped[str | None] = mapped_column(String(16), nullable=True, default=None)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")  # pending, locked, settled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user: Mapped["User"] = relationship("User", back_populates="predictions")
    match: Mapped["Match"] = relationship("Match", back_populates="predictions")
