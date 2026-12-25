"""Match ORM model."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    team_a: Mapped[str] = mapped_column(String(100), nullable=False)
    team_b: Mapped[str] = mapped_column(String(100), nullable=False)
    team_a_short: Mapped[str] = mapped_column(String(8), nullable=False, default="TMA")
    team_b_short: Mapped[str] = mapped_column(String(8), nullable=False, default="TMB")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="live", index=True)
    current_innings: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    overs_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    venue: Mapped[str] = mapped_column(String(150), nullable=False, default="Krikbuzz Arena, Mumbai")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    balls: Mapped[list["Ball"]] = relationship("Ball", back_populates="match", cascade="all, delete-orphan")
    predictions: Mapped[list["Prediction"]] = relationship("Prediction", back_populates="match", cascade="all, delete-orphan")
    chat_messages: Mapped[list["ChatMessage"]] = relationship("ChatMessage", back_populates="match", cascade="all, delete-orphan")
