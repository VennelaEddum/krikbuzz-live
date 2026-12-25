"""Leaderboard router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.models.match import Match
from app.schemas.prediction import LeaderboardResponse
from app.services.prediction_service import get_leaderboard
from app.utils.dependencies import get_db

router = APIRouter(prefix="/api/matches", tags=["Leaderboard"])


@router.get("/{match_id}/leaderboard", response_model=LeaderboardResponse)
def read_leaderboard(match_id: str, db: Session = Depends(get_db)) -> LeaderboardResponse:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    entries = get_leaderboard(db, match_id)
    return LeaderboardResponse(match_id=match_id, leaderboard=entries)
