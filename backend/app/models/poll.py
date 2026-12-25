"""Fan polls, options, and votes ORM models."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FanPoll(Base):
    __tablename__ = "fan_polls"
    __table_args__ = (
        Index("ix_fan_polls_match_cycle_status", "match_id", "cycle", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    poll_type: Mapped[str] = mapped_column(String(32), nullable=False, default="custom")  # winner, top_scorer, top_wicket_taker, potm, custom
    question: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", index=True)  # open, closed
    close_at_innings: Mapped[int | None] = mapped_column(Integer, nullable=True)
    close_at_over: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    options: Mapped[list["FanPollOption"]] = relationship(
        "FanPollOption", back_populates="poll", cascade="all, delete-orphan"
    )
    votes: Mapped[list["FanPollVote"]] = relationship(
        "FanPollVote", back_populates="poll", cascade="all, delete-orphan"
    )


class FanPollOption(Base):
    __tablename__ = "fan_poll_options"
    __table_args__ = (
        UniqueConstraint("poll_id", "label", name="uq_poll_option_label"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    poll_id: Mapped[int] = mapped_column(Integer, ForeignKey("fan_polls.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    vote_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    poll: Mapped["FanPoll"] = relationship("FanPoll", back_populates="options")


class FanPollVote(Base):
    __tablename__ = "fan_poll_votes"
    __table_args__ = (
        UniqueConstraint("poll_id", "user_id", name="uq_poll_vote_unique_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    poll_id: Mapped[int] = mapped_column(Integer, ForeignKey("fan_polls.id", ondelete="CASCADE"), nullable=False, index=True)
    option_id: Mapped[int] = mapped_column(Integer, ForeignKey("fan_poll_options.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    poll: Mapped["FanPoll"] = relationship("FanPoll", back_populates="votes")
