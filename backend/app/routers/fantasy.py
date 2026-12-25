"""Fantasy Cricket router."""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.fantasy import FantasyTeam
from app.models.match import Match
from app.models.user import User
from app.services.cricket_engine import compute_match_state
from app.services.fantasy_service import (
    FANTASY_SCORING_RULES,
    create_or_update_fantasy_team,
    get_fantasy_leaderboard,
    is_fantasy_locked,
    serialize_fantasy_team,
)
from app.utils.dependencies import get_current_user, get_db

router = APIRouter(prefix="/api/matches", tags=["Fantasy Cricket"])


class FantasyTeamCreate(BaseModel):
    team_name: str = Field(..., min_length=2, max_length=80)
    players: List[str] = Field(..., min_length=11, max_length=11)
    captain_name: str = Field(..., min_length=1)
    vice_captain_name: str = Field(..., min_length=1)


def _get_match_and_state(db: Session, match_id: str):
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
    return match, state


@router.get("/{match_id}/fantasy/rules")
def read_fantasy_rules(match_id: str, db: Session = Depends(get_db)) -> dict:
    match, state = _get_match_and_state(db, match_id)
    is_demo = (match.provider or "demo") == "demo"
    return {
        "match_id": match.id,
        "is_demo_scoring": is_demo,
        "scoring_label": "Demo Match Fantasy Scoring" if is_demo else "Official Match Fantasy Scoring",
        "locked": is_fantasy_locked(match, state),
        "rules": FANTASY_SCORING_RULES,
    }


@router.get("/{match_id}/fantasy/my-team")
def read_my_fantasy_team(
    match_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    match, state = _get_match_and_state(db, match_id)
    is_demo = (match.provider or "demo") == "demo"
    team = (
        db.query(FantasyTeam)
        .filter(
            FantasyTeam.user_id == current_user.id,
            FantasyTeam.match_id == match.id,
            FantasyTeam.cycle == match.current_cycle,
        )
        .first()
    )
    if team is None:
        return {"team": None, "locked": is_fantasy_locked(match, state), "is_demo_scoring": is_demo}
    return {"team": serialize_fantasy_team(db, team, state, match)}


@router.post("/{match_id}/fantasy-teams", status_code=201)
def submit_fantasy_team(
    match_id: str,
    payload: FantasyTeamCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    match, state = _get_match_and_state(db, match_id)
    team = create_or_update_fantasy_team(
        db=db,
        match=match,
        state=state,
        user=current_user,
        team_name=payload.team_name,
        player_names=payload.players,
        captain_name=payload.captain_name,
        vice_captain_name=payload.vice_captain_name,
    )
    return {"team": team}


@router.get("/{match_id}/fantasy-leaderboard")
def read_fantasy_leaderboard(match_id: str, db: Session = Depends(get_db)) -> dict:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    is_demo = (match.provider or "demo") == "demo"
    return {
        "match_id": match.id,
        "is_demo_scoring": is_demo,
        "leaderboard": get_fantasy_leaderboard(db, match),
    }
