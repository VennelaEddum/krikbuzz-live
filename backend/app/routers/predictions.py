"""Predictions router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.models.match import Match
from app.models.user import User
from app.schemas.prediction import PredictionCreate, PredictionOut
from app.services.prediction_service import create_prediction, get_user_predictions
from app.utils.dependencies import get_current_user, get_db

router = APIRouter(prefix="/api/matches", tags=["Predictions"])


def _get_match_or_404(db: Session, match_id: str) -> Match:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    return match


@router.post("/{match_id}/predictions", response_model=PredictionOut, status_code=201)
def submit_prediction(
    match_id: str,
    payload: PredictionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PredictionOut:
    match = _get_match_or_404(db, match_id)
    return create_prediction(db, match, current_user, payload)


@router.get("/{match_id}/predictions/me")
def my_predictions(
    match_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    _get_match_or_404(db, match_id)
    preds = get_user_predictions(db, match_id, current_user.id)
    return {"match_id": match_id, "predictions": [p.model_dump(mode="json") for p in preds]}
