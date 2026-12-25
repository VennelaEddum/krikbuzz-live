"""AI & factual match summary cache ORM model."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MatchSummary(Base):
    __tablename__ = "match_summaries"
    __table_args__ = (
        UniqueConstraint(
            "match_id", "cycle", "summary_type", "innings", "over_number",
            name="uq_match_summary_unique_scope",
        ),
        Index("ix_match_summaries_match_cycle", "match_id", "cycle"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    summary_type: Mapped[str] = mapped_column(String(32), nullable=False)  # over, innings, final, turning_points
    innings: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False, default=-1)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    narrative: Mapped[str] = mapped_column(Text, nullable=False)
    facts_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="deterministic_fallback")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
