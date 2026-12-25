"""Prediction and leaderboard schemas."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

VALID_BUCKETS = ("0-5", "6-10", "11+")


class PredictionCreate(BaseModel):
    innings: int = Field(..., ge=1, le=2)
    over: int = Field(..., ge=0, le=50)
    bucket: str

    @field_validator("bucket")
    @classmethod
    def validate_bucket(cls, v: str) -> str:
        cleaned = v.strip().replace("–", "-").replace("—", "-")
        if cleaned not in VALID_BUCKETS:
            raise ValueError(f"Bucket must be one of: {', '.join(VALID_BUCKETS)}.")
        return cleaned


class PredictionOut(BaseModel):
    id: int
    user_id: int
    match_id: str
    cycle: int
    innings: int
    over: int
    bucket: str
    points: Optional[int] = None
    actual_runs: Optional[int] = None
    actual_bucket: Optional[str] = None
    status: str
    created_at: datetime


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: int
    username: str
    total_points: int
    total_predictions: int
    correct_predictions: int
    adjacent_predictions: int
    accuracy: float


class LeaderboardResponse(BaseModel):
    match_id: str
    leaderboard: List[LeaderboardEntry]
