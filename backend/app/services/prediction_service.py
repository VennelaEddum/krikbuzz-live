"""Prediction creation, locking, scoring, and leaderboard aggregation."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.prediction import LeaderboardEntry, PredictionCreate, PredictionOut
from app.services.cricket_engine import bucket_for_runs, compute_match_state

BUCKET_ORDER = {"0-5": 0, "6-10": 1, "11+": 2}


def score_prediction(predicted_bucket: str, actual_runs: int) -> tuple[int, str]:
    """Calculate prediction points.

    Exact bucket: 10 points
    Adjacent bucket: 3 points
    Non-adjacent bucket: 0 points
    """
    actual_bucket = bucket_for_runs(actual_runs)
    diff = abs(BUCKET_ORDER[predicted_bucket] - BUCKET_ORDER[actual_bucket])
    if diff == 0:
        return 10, actual_bucket
    if diff == 1:
        return 3, actual_bucket
    return 0, actual_bucket


def _to_out(p: Prediction) -> PredictionOut:
    return PredictionOut(
        id=p.id,
        user_id=p.user_id,
        match_id=p.match_id,
        cycle=p.cycle,
        innings=p.innings,
        over=p.over_number,
        bucket=p.bucket,
        points=p.points,
        actual_runs=p.actual_runs,
        actual_bucket=p.actual_bucket,
        status=p.status,
        created_at=p.created_at,
    )


def create_prediction(db: Session, match: Match, user: User, payload: PredictionCreate) -> PredictionOut:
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

    if payload.over >= match.overs_limit:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Over must be less than match overs limit ({match.overs_limit}).",
        )

    # Lock check: reject if innings already completed or over has already started
    if payload.innings == 1:
        if state["_inn1_completed"] or payload.over in state["_inn1_started_overs"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Predictions are locked for innings 1, over {payload.over} (already started or completed).",
            )
    elif payload.innings == 2:
        if state["_inn2_completed"] or payload.over in state["_inn2_started_overs"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Predictions are locked for innings 2, over {payload.over} (already started or completed).",
            )

    existing = (
        db.query(Prediction)
        .filter(
            Prediction.user_id == user.id,
            Prediction.match_id == match.id,
            Prediction.cycle == match.current_cycle,
            Prediction.innings == payload.innings,
            Prediction.over_number == payload.over,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a prediction for this innings and over.",
        )

    prediction = Prediction(
        user_id=user.id,
        match_id=match.id,
        cycle=match.current_cycle,
        innings=payload.innings,
        over_number=payload.over,
        bucket=payload.bucket,
        status="pending",
    )
    db.add(prediction)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a prediction for this innings and over.",
        )
    db.refresh(prediction)
    return _to_out(prediction)


def lock_started_over_predictions(db: Session, match_id: str, cycle: int, innings: int, over_number: int) -> int:
    """Mark pending predictions as 'locked' as soon as the over's first ball is bowled."""
    updated = (
        db.query(Prediction)
        .filter(
            Prediction.match_id == match_id,
            Prediction.cycle == cycle,
            Prediction.innings == innings,
            Prediction.over_number == over_number,
            Prediction.status == "pending",
        )
        .update({"status": "locked"}, synchronize_session=False)
    )
    if updated:
        db.commit()
    return updated


def settle_completed_over_predictions(
    db: Session, match_id: str, cycle: int, innings: int, over_number: int
) -> List[Prediction]:
    """Compute actual runs for a completed over and award points to all predictions for it."""
    unsettled = (
        db.query(Prediction)
        .filter(
            Prediction.match_id == match_id,
            Prediction.cycle == cycle,
            Prediction.innings == innings,
            Prediction.over_number == over_number,
            Prediction.status != "settled",
        )
        .all()
    )
    if not unsettled:
        return []

    over_balls = (
        db.query(Ball)
        .filter(
            Ball.match_id == match_id,
            Ball.cycle == cycle,
            Ball.innings == innings,
            Ball.over_number == over_number,
        )
        .all()
    )
    actual_runs = sum(int(b.total_runs) for b in over_balls)

    for pred in unsettled:
        pts, actual_bucket = score_prediction(pred.bucket, actual_runs)
        pred.points = pts
        pred.actual_runs = actual_runs
        pred.actual_bucket = actual_bucket
        pred.status = "settled"

    db.commit()
    return unsettled


def get_user_predictions(db: Session, match_id: str, user_id: int) -> List[PredictionOut]:
    rows = (
        db.query(Prediction)
        .filter(Prediction.match_id == match_id, Prediction.user_id == user_id)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .all()
    )
    return [_to_out(r) for r in rows]


def get_leaderboard(db: Session, match_id: str) -> List[LeaderboardEntry]:
    rows = (
        db.query(Prediction, User.name)
        .join(User, User.id == Prediction.user_id)
        .filter(Prediction.match_id == match_id)
        .all()
    )

    stats: Dict[int, Dict[str, Any]] = defaultdict(
        lambda: {
            "username": "",
            "total_points": 0,
            "total_predictions": 0,
            "settled_predictions": 0,
            "correct_predictions": 0,
            "adjacent_predictions": 0,
        }
    )

    for pred, username in rows:
        entry = stats[pred.user_id]
        entry["username"] = username
        entry["total_predictions"] += 1
        if pred.status == "settled" and pred.points is not None:
            entry["settled_predictions"] += 1
            entry["total_points"] += int(pred.points)
            if pred.points == 10:
                entry["correct_predictions"] += 1
            elif pred.points == 3:
                entry["adjacent_predictions"] += 1

    sorted_items = sorted(
        stats.items(),
        key=lambda item: (
            -item[1]["total_points"],
            -item[1]["correct_predictions"],
            item[1]["username"].lower(),
        ),
    )

    leaderboard: List[LeaderboardEntry] = []
    for idx, (user_id, data) in enumerate(sorted_items, start=1):
        denom = data["settled_predictions"] or 0
        accuracy = round((data["correct_predictions"] / denom) * 100.0, 1) if denom > 0 else 0.0
        leaderboard.append(
            LeaderboardEntry(
                rank=idx,
                user_id=user_id,
                username=data["username"],
                total_points=data["total_points"],
                total_predictions=data["total_predictions"],
                correct_predictions=data["correct_predictions"],
                adjacent_predictions=data["adjacent_predictions"],
                accuracy=accuracy,
            )
        )
    return leaderboard
