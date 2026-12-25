"""Matches, balls replay, and admin simulation router."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.models.user import User
from app.schemas.match import BallOut, BallsResponse, MatchDetailResponse, MatchSummary, SimulateRequest
from app.services.ball_simulator import ball_simulator
from app.services.cricket_engine import ball_to_dict
from app.services.match_state_helper import build_match_state
from app.utils.dependencies import get_db, require_admin

router = APIRouter(prefix="/api/matches", tags=["Matches"])


def _get_match_or_404(db: Session, match_id: str) -> Match:
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    return match


def _build_state_for_match(db: Session, match: Match) -> dict:
    return build_match_state(db, match)


@router.get("")
def list_matches(db: Session = Depends(get_db)) -> dict:
    matches = db.query(Match).order_by(Match.created_at.asc()).all()
    summaries = []
    for m in matches:
        state = _build_state_for_match(db, m)
        summaries.append(
            MatchSummary(
                id=state["id"],
                team_a=state["team_a"],
                team_b=state["team_b"],
                team_a_short=state["team_a_short"],
                team_b_short=state["team_b_short"],
                status=state["status"],
                current_innings=state["current_innings"],
                current_cycle=state["current_cycle"],
                overs_limit=state["overs_limit"],
                venue=state["venue"],
                total_runs=state["total_runs"],
                total_wickets=state["total_wickets"],
                overs=state["overs"],
                run_rate=state["run_rate"],
                target=state["target"],
                required_run_rate=state["required_run_rate"],
                latest_seq=state["latest_seq"],
                batting_team=state["batting_team"],
                bowling_team=state["bowling_team"],
                provider=state["provider"],
                external_match_id=state["external_match_id"],
                match_format=state["match_format"],
                data_source=state["data_source"],
                source_label=state["source_label"],
                is_demo_data=state["is_demo_data"],
                has_ball_by_ball=state["has_ball_by_ball"],
                sync_status=state["sync_status"],
                last_synced_at=state["last_synced_at"],
                data_delay_note=state["data_delay_note"],
                scheduled_start=state["scheduled_start"],
                created_at=m.created_at,
            ).model_dump(mode="json")
        )
    return {"matches": summaries}


@router.get("/{match_id}", response_model=MatchDetailResponse)
def get_match_detail(match_id: str, db: Session = Depends(get_db)) -> MatchDetailResponse:
    match = _get_match_or_404(db, match_id)
    state = _build_state_for_match(db, match)
    return MatchDetailResponse(
        id=state["id"],
        team_a=state["team_a"],
        team_b=state["team_b"],
        team_a_short=state["team_a_short"],
        team_b_short=state["team_b_short"],
        status=state["status"],
        current_innings=state["current_innings"],
        current_cycle=state["current_cycle"],
        overs_limit=state["overs_limit"],
        venue=state["venue"],
        batting_team=state["batting_team"],
        bowling_team=state["bowling_team"],
        total_runs=state["total_runs"],
        total_wickets=state["total_wickets"],
        legal_balls=state["legal_balls"],
        overs=state["overs"],
        completed_overs=state["completed_overs"],
        current_over_number=state["current_over_number"],
        run_rate=state["run_rate"],
        target=state["target"],
        required_run_rate=state["required_run_rate"],
        balls_remaining=state["balls_remaining"],
        runs_needed=state["runs_needed"],
        result=state["result"],
        latest_seq=state["latest_seq"],
        extras_total=state["extras_total"],
        extras_breakdown=state["extras_breakdown"],
        total_fours=state["total_fours"],
        total_sixes=state["total_sixes"],
        striker=state["striker"],
        non_striker=state["non_striker"],
        current_bowler=state["current_bowler"],
        batting_card=state["batting_card"],
        bowling_card=state["bowling_card"],
        innings_summaries=state["innings_summaries"],
        recent_balls=[BallOut(**b) for b in state["recent_balls"]],
        next_predictable_over=state["next_predictable_over"],
        last_over_summary=state["last_over_summary"],
        provider=state["provider"],
        external_match_id=state["external_match_id"],
        match_format=state["match_format"],
        data_source=state["data_source"],
        source_label=state["source_label"],
        is_demo_data=state["is_demo_data"],
        has_ball_by_ball=state["has_ball_by_ball"],
        sync_status=state["sync_status"],
        last_synced_at=state["last_synced_at"],
        data_delay_note=state["data_delay_note"],
        scheduled_start=state["scheduled_start"],
    )


@router.get("/{match_id}/balls", response_model=BallsResponse)
def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    limit: Optional[int] = Query(default=None, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> BallsResponse:
    _get_match_or_404(db, match_id)
    query = (
        db.query(Ball)
        .filter(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
    )
    if limit is not None:
        query = query.limit(limit)
    rows = query.all()
    return BallsResponse(balls=[BallOut(**ball_to_dict(r)) for r in rows])


@router.post("/{match_id}/simulate")
async def simulate_deliveries(
    match_id: str,
    payload: SimulateRequest = SimulateRequest(),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    match = _get_match_or_404(db, match_id)
    if (match.provider or "demo") != "demo":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot simulate fake deliveries on a real external provider match.",
        )
    generated = []
    for idx in range(payload.count):
        step_seed = (payload.seed + idx) if payload.seed is not None else None
        result = await ball_simulator.step_match(
            match_id=match_id,
            seed=step_seed,
            override_delivery_type=payload.delivery_type,
            override_runs=payload.runs,
            override_wicket=payload.wicket,
            reset_cycle=(payload.reset_cycle and idx == 0),
        )
        generated.append(result["ball"])
    return {
        "match_id": match_id,
        "simulated_count": len(generated),
        "latest_ball": generated[-1] if generated else None,
        "balls": generated,
    }
