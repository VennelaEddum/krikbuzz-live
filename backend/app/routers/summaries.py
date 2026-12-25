"""AI Match Summaries router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.models.user import User
from app.services.match_state_helper import build_match_state
from app.services.summary_service import generate_and_cache_summary, list_summaries
from app.services.websocket_manager import ws_manager
from app.utils.dependencies import get_current_user, get_db

router = APIRouter(prefix="/api/matches", tags=["Match Summaries"])


class SummaryGenerateRequest(BaseModel):
    summary_type: str = "innings"  # innings, over, final
    innings: int = 1
    over_number: int = -1
    force_refresh: bool = False


@router.get("/{match_id}/summaries")
def read_summaries(
    match_id: str,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    return {
        "match_id": match.id,
        "summaries": list_summaries(db, match.id, match.current_cycle, limit=limit),
    }


@router.post("/{match_id}/summaries/generate")
async def generate_summary(
    match_id: str,
    payload: SummaryGenerateRequest = SummaryGenerateRequest(),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    if payload.summary_type not in ("innings", "over", "final"):
        raise HTTPException(status_code=422, detail="summary_type must be innings, over, or final.")

    balls = (
        db.query(Ball)
        .filter(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
        .order_by(Ball.seq.asc())
        .all()
    )
    state = build_match_state(db, match, balls=balls)
    summary = await generate_and_cache_summary(
        db=db,
        match=match,
        balls=balls,
        state=state,
        summary_type=payload.summary_type,
        innings=payload.innings or state["current_innings"],
        over_number=payload.over_number,
        force_refresh=payload.force_refresh,
    )
    await ws_manager.broadcast_event(match.id, summary)
    return {"summary": summary}
