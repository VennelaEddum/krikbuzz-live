"""Persistent, deduplicated Smart Match Notifications service."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.models.notification import Notification, NotificationPreference, NotificationRead
from app.models.user import User

CATEGORY_PREF_MAP = {
    "wicket": "wickets",
    "milestone": "milestones",
    "boundary": "boundaries",
    "over_summary": "over_summaries",
    "innings_complete": "innings_complete",
    "match_complete": "match_complete",
}


def _create_dedup_notification(
    db: Session,
    match_id: str,
    cycle: int,
    event_key: str,
    category: str,
    title: str,
    message: str,
) -> Optional[Dict[str, Any]]:
    exists = (
        db.query(Notification.id)
        .filter(Notification.match_id == match_id, Notification.event_key == event_key)
        .first()
    )
    if exists:
        return None
    row = Notification(
        match_id=match_id,
        cycle=cycle,
        event_key=event_key,
        category=category,
        title=title,
        message=message,
        created_at=datetime.now(timezone.utc),
    )
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        return None
    return serialize_notification(row, is_read=False)


def serialize_notification(row: Notification, is_read: bool = False) -> Dict[str, Any]:
    ts = row.created_at
    ts_str = ts.isoformat() if ts.tzinfo else ts.replace(tzinfo=timezone.utc).isoformat()
    if ts_str.endswith("+00:00"):
        ts_str = ts_str[:-6] + "Z"
    return {
        "type": "notification",
        "id": row.id,
        "match_id": row.match_id,
        "cycle": row.cycle,
        "category": row.category,
        "title": row.title,
        "message": row.message,
        "is_read": is_read,
        "created_at": ts_str,
    }


def generate_notifications_for_ball(
    db: Session,
    match: Match,
    ball: Ball,
    prev_state: Dict[str, Any],
    new_state: Dict[str, Any],
    over_completed: bool,
) -> List[Dict[str, Any]]:
    """Generate deduplicated notifications for key match events triggered by a ball."""
    created: List[Dict[str, Any]] = []
    cycle = match.current_cycle

    # 1. Wicket
    if ball.wicket:
        item = _create_dedup_notification(
            db, match.id, cycle,
            event_key=f"c{cycle}:wkt:{ball.seq}",
            category="wicket",
            title=f"WICKET! {ball.batsman_out or ball.striker} out",
            message=f"{ball.bowler} struck ({ball.wicket_type or 'out'}) at {ball.over_number}.{ball.ball_number}. Score: {new_state['total_runs']}/{new_state['total_wickets']}.",
        )
        if item:
            created.append(item)

    # 2. Boundary / Six
    if (ball.delivery_type or "legal") in ("legal", "no_ball") and int(ball.runs or 0) == 6:
        item = _create_dedup_notification(
            db, match.id, cycle,
            event_key=f"c{cycle}:six:{ball.seq}",
            category="boundary",
            title=f"SIX by {ball.striker}!",
            message=f"Smashed off {ball.bowler} at {ball.over_number}.{ball.ball_number}!",
        )
        if item:
            created.append(item)
    elif (ball.delivery_type or "legal") in ("legal", "no_ball") and int(ball.runs or 0) == 4:
        item = _create_dedup_notification(
            db, match.id, cycle,
            event_key=f"c{cycle}:four:{ball.seq}",
            category="boundary",
            title=f"FOUR by {ball.striker}!",
            message=f"Driven past the ropes off {ball.bowler} at {ball.over_number}.{ball.ball_number}.",
        )
        if item:
            created.append(item)

    # 3. Fifties & Centuries
    prev_bat_runs = {b["name"]: int(b["runs"]) for b in prev_state.get("_all_batters", [])}
    for b in new_state.get("_all_batters", []):
        name = b["name"]
        r_now = int(b["runs"])
        r_prev = prev_bat_runs.get(name, 0)
        if r_prev < 50 <= r_now:
            item = _create_dedup_notification(
                db, match.id, cycle,
                event_key=f"c{cycle}:inn{b.get('innings', ball.innings)}:50:{name}",
                category="milestone",
                title=f"FIFTY for {name}!",
                message=f"{name} reached {r_now} runs off {b['balls']} balls.",
            )
            if item:
                created.append(item)
        if r_prev < 100 <= r_now:
            item = _create_dedup_notification(
                db, match.id, cycle,
                event_key=f"c{cycle}:inn{b.get('innings', ball.innings)}:100:{name}",
                category="milestone",
                title=f"CENTURY for {name}!",
                message=f"{name} brought up a sensational hundred ({r_now} off {b['balls']} balls)!",
            )
            if item:
                created.append(item)

    # 4. End of Over Summary
    if over_completed and ball.over_number >= 0:
        ov_runs = (
            db.query(Ball)
            .filter(
                Ball.match_id == match.id,
                Ball.cycle == cycle,
                Ball.innings == ball.innings,
                Ball.over_number == ball.over_number,
            )
            .all()
        )
        tot = sum(int(x.total_runs or 0) for x in ov_runs)
        wkts = sum(1 for x in ov_runs if x.wicket)
        item = _create_dedup_notification(
            db, match.id, cycle,
            event_key=f"c{cycle}:inn{ball.innings}:ov{ball.over_number}",
            category="over_summary",
            title=f"End of Over {ball.over_number} (Inn {ball.innings})",
            message=f"{tot} run{'s' if tot != 1 else ''}, {wkts} wicket{'s' if wkts != 1 else ''}. Score: {new_state['total_runs']}/{new_state['total_wickets']}.",
        )
        if item:
            created.append(item)

    # 5. Innings Completion
    if int(prev_state.get("current_innings", 1)) == 1 and int(new_state.get("current_innings", 1)) == 2:
        item = _create_dedup_notification(
            db, match.id, cycle,
            event_key=f"c{cycle}:inn1_complete",
            category="innings_complete",
            title="Innings Break!",
            message=f"{match.team_a} finished innings 1. Target for {match.team_b}: {new_state.get('target')}.",
        )
        if item:
            created.append(item)

    # 6. Match Completion
    if prev_state.get("status") != "completed" and new_state.get("status") == "completed":
        item = _create_dedup_notification(
            db, match.id, cycle,
            event_key=f"c{cycle}:match_complete",
            category="match_complete",
            title="Match Complete!",
            message=new_state.get("result") or "The match has concluded.",
        )
        if item:
            created.append(item)

    return created


def get_or_create_preferences(db: Session, user: User) -> NotificationPreference:
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == user.id).first()
    if pref is None:
        pref = NotificationPreference(user_id=user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def list_notifications(
    db: Session,
    user: Optional[User],
    match_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Dict[str, Any]:
    query = db.query(Notification)
    if match_id:
        query = query.filter(Notification.match_id == match_id)

    allowed_cats: Optional[set[str]] = None
    read_ids: set[int] = set()
    if user is not None:
        pref = get_or_create_preferences(db, user)
        allowed_cats = {
            cat for cat, field in CATEGORY_PREF_MAP.items() if getattr(pref, field, True)
        }
        if allowed_cats:
            query = query.filter(Notification.category.in_(allowed_cats))
        else:
            return {"notifications": [], "unread_count": 0, "total": 0}
        read_ids = {
            r.notification_id
            for r in db.query(NotificationRead).filter(NotificationRead.user_id == user.id).all()
        }

    total = query.count()
    rows = query.order_by(Notification.id.desc()).offset(offset).limit(limit).all()
    unread_count = (
        sum(1 for r in query.all() if r.id not in read_ids)
        if user is not None
        else total
    )
    items = [serialize_notification(r, is_read=(r.id in read_ids)) for r in rows]
    return {"notifications": items, "unread_count": unread_count, "total": total}


def mark_notification_read(db: Session, user: User, notification_id: int) -> bool:
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if notif is None:
        return False
    exists = (
        db.query(NotificationRead)
        .filter(NotificationRead.user_id == user.id, NotificationRead.notification_id == notification_id)
        .first()
    )
    if exists is None:
        db.add(NotificationRead(user_id=user.id, notification_id=notification_id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    return True


def mark_all_notifications_read(db: Session, user: User, match_id: Optional[str] = None) -> int:
    q = db.query(Notification.id)
    if match_id:
        q = q.filter(Notification.match_id == match_id)
    all_ids = [r[0] for r in q.all()]
    already = {
        r[0]
        for r in db.query(NotificationRead.notification_id).filter(NotificationRead.user_id == user.id).all()
    }
    added = 0
    for nid in all_ids:
        if nid not in already:
            db.add(NotificationRead(user_id=user.id, notification_id=nid))
            added += 1
    if added:
        db.commit()
    return added
