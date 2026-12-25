"""Analytics, Win Probability, and Player Comparison router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.services.analytics_service import (
    compute_head_to_head,
    compute_match_analytics,
    get_player_stats_by_identifier,
    list_match_players,
)
from app.services.cricket_engine import compute_match_state
from app.services.match_state_helper import build_match_state, get_match_provenance
from app.services.win_probability import get_win_probability_timeline
from app.utils.dependencies import get_db

router = APIRouter(tags=["Analytics & Win Probability"])


def _get_match_or_404(db: Session, match_id: str) -> Match:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    return match


def _load_match_balls_and_state(db: Session, match: Match):
    balls = (
        db.query(Ball)
        .filter(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
        .order_by(Ball.seq.asc())
        .all()
    )
    state = build_match_state(db, match, balls=balls)
    return balls, state


@router.get("/api/matches/{match_id}/win-probability")
def read_win_probability(
    match_id: str,
    limit: int = Query(default=120, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict:
    match = _get_match_or_404(db, match_id)
    _balls, state = _load_match_balls_and_state(db, match)
    return get_win_probability_timeline(db, match.id, match.current_cycle, state, limit=limit)


@router.get("/api/matches/{match_id}/analytics")
def read_match_analytics(match_id: str, db: Session = Depends(get_db)) -> dict:
    match = _get_match_or_404(db, match_id)
    balls, state = _load_match_balls_and_state(db, match)
    return compute_match_analytics(match, balls, state)


@router.get("/api/matches/{match_id}/players")
def read_match_players(match_id: str, db: Session = Depends(get_db)) -> dict:
    match = _get_match_or_404(db, match_id)
    prov = get_match_provenance(match)
    return {
        "match_id": match.id,
        "is_demo_data": prov["is_demo_data"],
        "data_source": prov["data_source"],
        "players": list_match_players(match),
    }


@router.get("/api/players/compare")
def compare_players(
    player1_id: str = Query(..., min_length=1),
    player2_id: str = Query(..., min_length=1),
    match_id: str = Query(default="demo"),
    db: Session = Depends(get_db),
) -> dict:
    match = _get_match_or_404(db, match_id)
    prov = get_match_provenance(match)
    balls, _state = _load_match_balls_and_state(db, match)
    p1 = get_player_stats_by_identifier(db, match, balls, player1_id)
    p2 = get_player_stats_by_identifier(db, match, balls, player2_id)
    if p1 is None or p2 is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or both players were not found in this match.")
    h2h = compute_head_to_head(balls, p1["name"], p2["name"])
    return {
        "match_id": match.id,
        "is_demo_data": prov["is_demo_data"],
        "data_source": prov["data_source"],
        "player1": p1,
        "player2": p2,
        "head_to_head": h2h,
    }


@router.get("/api/players/{player_id}/statistics")
def read_player_statistics(
    player_id: str,
    match_id: str = Query(default="demo"),
    db: Session = Depends(get_db),
) -> dict:
    match = _get_match_or_404(db, match_id)
    balls, _state = _load_match_balls_and_state(db, match)
    stats = get_player_stats_by_identifier(db, match, balls, player_id)
    if stats is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Player '{player_id}' not found.")
    return stats
