"""Fan chat service with sliding-window rate limiting and AI moderation gate."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Deque, Dict, List

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models.chat import ChatMessage
from app.models.user import User
from app.schemas.chat import ChatMessageOut
from app.services.ai_moderation import moderate_message
from app.services.websocket_manager import ws_manager


class SlidingWindowRateLimiter:
    """Thread-safe per-user sliding-window rate limiter."""

    def __init__(self, max_events: int, window_seconds: int) -> None:
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events: Dict[int, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check_and_record(self, user_id: int) -> tuple[bool, float]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._events[user_id]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= self.max_events:
                retry_after = max(0.5, (dq[0] + self.window_seconds) - now)
                return False, retry_after
            dq.append(now)
            return True, 0.0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


chat_rate_limiter = SlidingWindowRateLimiter(
    max_events=settings.chat_rate_limit_max,
    window_seconds=settings.chat_rate_limit_window_seconds,
)


def _to_out(msg: ChatMessage, username: str) -> ChatMessageOut:
    ts = msg.created_at
    ts_str = ts.isoformat() if ts.tzinfo else ts.replace(tzinfo=timezone.utc).isoformat()
    if ts_str.endswith("+00:00"):
        ts_str = ts_str[:-6] + "Z"
    return ChatMessageOut(
        type="chat",
        id=msg.id,
        user_id=msg.user_id,
        username=username,
        match_id=msg.match_id,
        text=msg.text,
        moderation_status=msg.moderation_status,
        created_at=ts_str,
    )


def get_chat_history(db: Session, match_id: str, limit: int = 100) -> List[ChatMessageOut]:
    rows = (
        db.query(ChatMessage, User.name)
        .join(User, User.id == ChatMessage.user_id)
        .filter(ChatMessage.match_id == match_id, ChatMessage.moderation_status == "approved")
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(limit)
        .all()
    )
    items = [_to_out(msg, name) for msg, name in rows]
    items.reverse()
    return items


async def post_chat_message(db: Session, match_id: str, user: User, text: str) -> ChatMessageOut:
    # 1. Enforce rate limit (max 5 messages / 10 seconds per user)
    allowed, retry_after = chat_rate_limiter.check_and_record(user.id)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Maximum {settings.chat_rate_limit_max} messages per {settings.chat_rate_limit_window_seconds} seconds.",
            headers={"Retry-After": f"{retry_after:.1f}"},
        )

    # 2. AI moderation (with conservative local fallback) — blocks harmful messages BEFORE saving or broadcasting
    moderation = await moderate_message(text)
    if not moderation.allowed:
        raise HTTPException(
            status_code=422,
            detail=moderation.reason or "Message blocked by content moderation.",
        )

    # 3. Persist approved message
    msg = ChatMessage(
        user_id=user.id,
        match_id=match_id,
        text=text.strip(),
        moderation_status="approved",
        created_at=datetime.now(timezone.utc),
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    out = _to_out(msg, user.name)

    # 4. Broadcast live to connected WebSocket clients
    await ws_manager.broadcast_event(match_id, out.model_dump())
    return out
