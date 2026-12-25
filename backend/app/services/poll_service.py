"""Fan Polls service: seeding, voting with single-vote enforcement, admin CRUD, auto-close."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.match import Match
from app.models.poll import FanPoll, FanPollOption, FanPollVote
from app.models.user import User
from app.services.cricket_engine import get_roster


def ensure_default_polls(db: Session, match: Match) -> None:
    """Seed the 4 standard match polls for a cycle if none exist yet."""
    exists = (
        db.query(FanPoll.id)
        .filter(FanPoll.match_id == match.id, FanPoll.cycle == match.current_cycle)
        .first()
    )
    if exists:
        return

    bat_a, bowl_a = get_roster(match.team_a, True)
    bat_b, bowl_b = get_roster(match.team_b, False)

    defaults = [
        ("winner", "Who will win the match?", [match.team_a, match.team_b], 2, 19),
        ("top_scorer", "Who will score the most runs?", [bat_a[0], bat_a[2], bat_b[0], bat_b[1]], 2, 18),
        ("top_wicket_taker", "Who will take the most wickets?", [bowl_a[0], bowl_b[0], bowl_a[2], bowl_b[1]], 2, 18),
        ("potm", "Who will be Player of the Match?", [bat_a[0], bat_b[0], bowl_a[0], bowl_b[0]], None, None),
    ]
    for ptype, question, options, close_inn, close_ov in defaults:
        poll = FanPoll(
            match_id=match.id,
            cycle=match.current_cycle,
            poll_type=ptype,
            question=question,
            status="open",
            close_at_innings=close_inn,
            close_at_over=close_ov,
        )
        db.add(poll)
        db.flush()
        for label in dict.fromkeys(options):
            db.add(FanPollOption(poll_id=poll.id, label=label, vote_count=0))
    db.commit()


def serialize_poll(poll: FanPoll, user_option_id: Optional[int] = None) -> Dict[str, Any]:
    total_votes = sum(int(o.vote_count) for o in poll.options)
    return {
        "type": "poll_update",
        "id": poll.id,
        "match_id": poll.match_id,
        "cycle": poll.cycle,
        "poll_type": poll.poll_type,
        "question": poll.question,
        "status": poll.status,
        "close_at_innings": poll.close_at_innings,
        "close_at_over": poll.close_at_over,
        "total_votes": total_votes,
        "user_voted_option_id": user_option_id,
        "options": [
            {
                "id": o.id,
                "label": o.label,
                "vote_count": o.vote_count,
                "percentage": round((o.vote_count / total_votes) * 100.0, 1) if total_votes > 0 else 0.0,
            }
            for o in poll.options
        ],
    }


def list_polls(db: Session, match: Match, user: Optional[User] = None) -> List[Dict[str, Any]]:
    ensure_default_polls(db, match)
    polls = (
        db.query(FanPoll)
        .filter(FanPoll.match_id == match.id, FanPoll.cycle == match.current_cycle)
        .order_by(FanPoll.id.asc())
        .all()
    )
    user_votes: Dict[int, int] = {}
    if user is not None and polls:
        poll_ids = [p.id for p in polls]
        for v in (
            db.query(FanPollVote)
            .filter(FanPollVote.user_id == user.id, FanPollVote.poll_id.in_(poll_ids))
            .all()
        ):
            user_votes[v.poll_id] = v.option_id
    return [serialize_poll(p, user_votes.get(p.id)) for p in polls]


def create_poll(
    db: Session,
    match: Match,
    admin: User,
    question: str,
    options: List[str],
    poll_type: str = "custom",
    close_at_innings: Optional[int] = None,
    close_at_over: Optional[int] = None,
) -> Dict[str, Any]:
    cleaned_q = question.strip()
    cleaned_opts = list(dict.fromkeys(o.strip() for o in options if o and o.strip()))
    if len(cleaned_q) < 4:
        raise HTTPException(status_code=422, detail="Poll question must be at least 4 characters.")
    if len(cleaned_opts) < 2 or len(cleaned_opts) > 6:
        raise HTTPException(status_code=422, detail="Provide between 2 and 6 unique poll options.")

    poll = FanPoll(
        match_id=match.id,
        cycle=match.current_cycle,
        poll_type=poll_type,
        question=cleaned_q,
        status="open",
        close_at_innings=close_at_innings,
        close_at_over=close_at_over,
        created_by=admin.id,
    )
    db.add(poll)
    db.flush()
    for label in cleaned_opts:
        db.add(FanPollOption(poll_id=poll.id, label=label, vote_count=0))
    db.commit()
    db.refresh(poll)
    return serialize_poll(poll)


def cast_vote(db: Session, poll_id: int, option_id: int, user: User) -> Dict[str, Any]:
    poll = db.query(FanPoll).filter(FanPoll.id == poll_id).first()
    if poll is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Poll not found.")
    if poll.status != "open":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This poll is closed.")

    option = db.query(FanPollOption).filter(FanPollOption.id == option_id, FanPollOption.poll_id == poll.id).first()
    if option is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Poll option not found.")

    existing = (
        db.query(FanPollVote)
        .filter(FanPollVote.poll_id == poll.id, FanPollVote.user_id == user.id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You have already voted in this poll.")

    db.add(FanPollVote(poll_id=poll.id, option_id=option.id, user_id=user.id))
    option.vote_count = int(option.vote_count) + 1
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You have already voted in this poll.")
    db.refresh(poll)
    return serialize_poll(poll, user_option_id=option.id)


def close_poll(db: Session, poll_id: int) -> Dict[str, Any]:
    poll = db.query(FanPoll).filter(FanPoll.id == poll_id).first()
    if poll is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Poll not found.")
    if poll.status != "closed":
        poll.status = "closed"
        poll.closed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(poll)
    return serialize_poll(poll)


def auto_close_polls_for_state(db: Session, match: Match, state: Dict[str, Any]) -> List[Dict[str, Any]]:
    open_polls = (
        db.query(FanPoll)
        .filter(FanPoll.match_id == match.id, FanPoll.cycle == match.current_cycle, FanPoll.status == "open")
        .all()
    )
    closed_updates: List[Dict[str, Any]] = []
    cur_inn = int(state.get("current_innings", 1))
    cur_ov = int(state.get("completed_overs", 0))
    completed = state.get("status") == "completed"

    for p in open_polls:
        should_close = completed
        if not should_close and p.close_at_innings is not None:
            if cur_inn > p.close_at_innings:
                should_close = True
            elif cur_inn == p.close_at_innings and p.close_at_over is not None and cur_ov >= p.close_at_over:
                should_close = True
        if should_close:
            p.status = "closed"
            p.closed_at = datetime.now(timezone.utc)
            closed_updates.append(serialize_poll(p))
    if closed_updates:
        db.commit()
    return closed_updates
