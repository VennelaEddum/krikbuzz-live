"""Smart Match Notifications router."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.notification_service import (
    get_or_create_preferences,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)
from app.utils.dependencies import get_current_user, get_db, get_optional_user

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


class PreferencesUpdate(BaseModel):
    wickets: Optional[bool] = None
    milestones: Optional[bool] = None
    boundaries: Optional[bool] = None
    over_summaries: Optional[bool] = None
    innings_complete: Optional[bool] = None
    match_complete: Optional[bool] = None
    browser_enabled: Optional[bool] = None


@router.get("")
def read_notifications(
    match_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> dict:
    return list_notifications(db, user=current_user, match_id=match_id, limit=limit, offset=offset)


@router.get("/preferences")
def read_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    pref = get_or_create_preferences(db, current_user)
    return {
        "wickets": pref.wickets,
        "milestones": pref.milestones,
        "boundaries": pref.boundaries,
        "over_summaries": pref.over_summaries,
        "innings_complete": pref.innings_complete,
        "match_complete": pref.match_complete,
        "browser_enabled": pref.browser_enabled,
    }


@router.put("/preferences")
def update_preferences(
    payload: PreferencesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    pref = get_or_create_preferences(db, current_user)
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(pref, field, bool(val))
    pref.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(pref)
    return {
        "wickets": pref.wickets,
        "milestones": pref.milestones,
        "boundaries": pref.boundaries,
        "over_summaries": pref.over_summaries,
        "innings_complete": pref.innings_complete,
        "match_complete": pref.match_complete,
        "browser_enabled": pref.browser_enabled,
    }


@router.post("/read-all")
def mark_all_read(
    match_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    count = mark_all_notifications_read(db, current_user, match_id=match_id)
    return {"marked_read": count}


@router.patch("/{notification_id}/read")
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    ok = mark_notification_read(db, current_user, notification_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    return {"id": notification_id, "is_read": True}
