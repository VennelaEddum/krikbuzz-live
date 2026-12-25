"""Fan Chat router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.models.match import Match
from app.models.user import User
from app.schemas.chat import ChatCreate, ChatMessageOut
from app.services.chat_service import get_chat_history, post_chat_message
from app.utils.dependencies import get_current_user, get_db

router = APIRouter(prefix="/api/matches", tags=["Chat"])


def _get_match_or_404(db: Session, match_id: str) -> Match:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    return match


@router.get("/{match_id}/chat")
def list_chat(
    match_id: str,
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict:
    _get_match_or_404(db, match_id)
    messages = get_chat_history(db, match_id, limit=limit)
    return {"match_id": match_id, "messages": [m.model_dump() for m in messages]}


@router.post("/{match_id}/chat", response_model=ChatMessageOut, status_code=201)
async def send_chat(
    match_id: str,
    payload: ChatCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatMessageOut:
    _get_match_or_404(db, match_id)
    return await post_chat_message(db, match_id, current_user, payload.text)
