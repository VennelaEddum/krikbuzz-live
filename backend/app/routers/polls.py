"""Fan Polls & Community Challenges router."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models.match import Match
from app.models.user import User
from app.services.poll_service import cast_vote, close_poll, create_poll, list_polls
from app.services.websocket_manager import ws_manager
from app.utils.dependencies import get_current_user, get_db, get_optional_user, require_admin

router = APIRouter(tags=["Fan Polls"])


class PollCreateRequest(BaseModel):
    question: str = Field(..., min_length=4, max_length=240)
    options: List[str] = Field(..., min_length=2, max_length=6)
    poll_type: str = Field(default="custom")
    close_at_innings: Optional[int] = Field(default=None, ge=1, le=2)
    close_at_over: Optional[int] = Field(default=None, ge=0, le=50)


class PollVoteRequest(BaseModel):
    option_id: int = Field(..., ge=1)


@router.get("/api/matches/{match_id}/polls")
def read_polls(
    match_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> dict:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    return {"match_id": match.id, "polls": list_polls(db, match, current_user)}


@router.post("/api/matches/{match_id}/polls", status_code=201)
async def create_match_poll(
    match_id: str,
    payload: PollCreateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    poll = create_poll(
        db=db,
        match=match,
        admin=admin,
        question=payload.question,
        options=payload.options,
        poll_type=payload.poll_type,
        close_at_innings=payload.close_at_innings,
        close_at_over=payload.close_at_over,
    )
    await ws_manager.broadcast_event(match.id, poll)
    return {"poll": poll}


@router.post("/api/polls/{poll_id}/vote")
async def vote_poll(
    poll_id: int,
    payload: PollVoteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    poll = cast_vote(db, poll_id, payload.option_id, current_user)
    await ws_manager.broadcast_event(poll["match_id"], poll)
    return {"poll": poll}


@router.patch("/api/polls/{poll_id}/close")
async def close_match_poll(
    poll_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    poll = close_poll(db, poll_id)
    await ws_manager.broadcast_event(poll["match_id"], poll)
    return {"poll": poll}
