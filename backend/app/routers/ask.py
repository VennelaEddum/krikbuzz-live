"""Ask the Match AI Assistant router."""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Deque, Dict, List, Tuple

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.models.user import User
from app.schemas.chat import AskRequest, AskResponse
from app.services.ai_assistant import answer_match_question
from app.services.cricket_engine import compute_match_state
from app.utils.dependencies import get_current_user, get_db

router = APIRouter(prefix="/api/matches", tags=["AI Assistant"])

# Lightweight per-(user, match) conversation history for UI continuity
_ask_history: Dict[Tuple[int, str], Deque[dict]] = defaultdict(lambda: deque(maxlen=20))


@router.post("/{match_id}/ask", response_model=AskResponse)
async def ask_match(
    match_id: str,
    payload: AskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AskResponse:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")

    balls = (
        db.query(Ball)
        .filter(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
        .order_by(Ball.seq.asc())
        .all()
    )
    state = compute_match_state(
        team_a=match.team_a,
        team_b=match.team_b,
        overs_limit=match.overs_limit,
        balls=balls,
        match_id=match.id,
        status=match.status,
        venue=match.venue,
        current_cycle=match.current_cycle,
        team_a_short=match.team_a_short,
        team_b_short=match.team_b_short,
    )

    result = await answer_match_question(payload.question, state)
    _ask_history[(current_user.id, match_id)].append(
        {
            "question": payload.question,
            "answer": result["answer"],
            "source": result["source"],
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
    )
    return AskResponse(**result)


@router.get("/{match_id}/ask/history")
def ask_history(
    match_id: str,
    current_user: User = Depends(get_current_user),
) -> dict:
    items: List[dict] = list(_ask_history.get((current_user.id, match_id), ()))
    return {"match_id": match_id, "history": items}
