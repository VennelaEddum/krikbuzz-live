"""Fantasy Cricket service: configurable rules, playing XI validation, idempotent ball scoring, leaderboard."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.fantasy import FantasyPoints, FantasyTeam, FantasyTeamPlayer
from app.models.match import Match
from app.models.user import User
from app.services.analytics_service import list_match_players

FANTASY_SCORING_RULES: Dict[str, Any] = {
    "run": 1.0,
    "four_bonus": 1.0,
    "six_bonus": 2.0,
    "wicket": 25.0,
    "caught_bonus": 8.0,
    "bowled_lbw_bonus": 8.0,
    "dot_ball_bowler": 1.0,
    "captain_multiplier": 2.0,
    "vice_captain_multiplier": 1.5,
    "team_size": 11,
    "lock_after_overs": 5,  # Teams lock once innings 1 completes 5 overs (or match completed)
}


def is_fantasy_locked(match: Match, state: Dict[str, Any]) -> bool:
    if state.get("status") == "completed":
        return True
    if int(state.get("current_innings", 1)) > 1:
        return True
    # Allow editing during demo match's first 5 overs so learners can test easily
    return int(state.get("completed_overs", 0)) >= FANTASY_SCORING_RULES["lock_after_overs"]


def _player_points_events_for_ball(ball: Ball) -> List[tuple[str, str, float]]:
    events: List[tuple[str, str, float]] = []
    dt = ball.delivery_type or "legal"
    runs = int(ball.runs or 0)

    if dt in ("legal", "no_ball") and runs > 0:
        events.append((ball.striker, "run", runs * FANTASY_SCORING_RULES["run"]))
        if runs == 4:
            events.append((ball.striker, "four_bonus", FANTASY_SCORING_RULES["four_bonus"]))
        elif runs == 6:
            events.append((ball.striker, "six_bonus", FANTASY_SCORING_RULES["six_bonus"]))

    if dt in ("legal", "bye", "leg_bye") and int(ball.total_runs or 0) == 0 and not ball.wicket:
        events.append((ball.bowler, "dot_ball_bowler", FANTASY_SCORING_RULES["dot_ball_bowler"]))

    if ball.wicket:
        wtype = (ball.wicket_type or "").lower()
        if wtype != "run out":
            events.append((ball.bowler, "wicket", FANTASY_SCORING_RULES["wicket"]))
            if wtype in ("bowled", "lbw"):
                events.append((ball.bowler, "bowled_lbw_bonus", FANTASY_SCORING_RULES["bowled_lbw_bonus"]))
            elif "caught" in wtype:
                events.append((ball.bowler, "caught_bonus", FANTASY_SCORING_RULES["caught_bonus"]))

    return events


def award_fantasy_points_for_ball(db: Session, match: Match, ball: Ball) -> Dict[str, Any]:
    """Idempotently record fantasy point events for a delivery and recalculate team totals."""
    events = _player_points_events_for_ball(ball)
    inserted = 0
    for player_name, event_type, pts in events:
        exists = (
            db.query(FantasyPoints.id)
            .filter(
                FantasyPoints.match_id == match.id,
                FantasyPoints.ball_seq == ball.seq,
                FantasyPoints.player_name == player_name,
                FantasyPoints.event_type == event_type,
            )
            .first()
        )
        if exists:
            continue
        db.add(
            FantasyPoints(
                match_id=match.id,
                cycle=match.current_cycle,
                ball_seq=ball.seq,
                player_name=player_name,
                event_type=event_type,
                points=pts,
            )
        )
        try:
            db.flush()
            inserted += 1
        except IntegrityError:
            db.rollback()
    if inserted:
        db.commit()
    recalculate_fantasy_teams(db, match.id, match.current_cycle)
    return {
        "type": "fantasy_points_update",
        "match_id": match.id,
        "cycle": match.current_cycle,
        "seq": ball.seq,
        "events_awarded": inserted,
        "is_demo_scoring": ((match.provider or "demo") == "demo"),
    }


def _player_totals_map(db: Session, match_id: str, cycle: int) -> Dict[str, float]:
    rows = (
        db.query(FantasyPoints.player_name, func.sum(FantasyPoints.points))
        .filter(FantasyPoints.match_id == match_id, FantasyPoints.cycle == cycle)
        .group_by(FantasyPoints.player_name)
        .all()
    )
    return {name: float(total or 0.0) for name, total in rows}


def recalculate_fantasy_teams(db: Session, match_id: str, cycle: int) -> None:
    totals = _player_totals_map(db, match_id, cycle)
    teams = (
        db.query(FantasyTeam)
        .filter(FantasyTeam.match_id == match_id, FantasyTeam.cycle == cycle)
        .all()
    )
    cap_mult = FANTASY_SCORING_RULES["captain_multiplier"]
    vc_mult = FANTASY_SCORING_RULES["vice_captain_multiplier"]
    changed = False
    for team in teams:
        score = 0.0
        for p in team.players:
            base = totals.get(p.player_name, 0.0)
            if p.is_captain:
                score += base * cap_mult
            elif p.is_vice_captain:
                score += base * vc_mult
            else:
                score += base
        rounded = round(score, 1)
        if team.total_points != rounded:
            team.total_points = rounded
            team.updated_at = datetime.now(timezone.utc)
            changed = True
    if changed:
        db.commit()


def create_or_update_fantasy_team(
    db: Session,
    match: Match,
    state: Dict[str, Any],
    user: User,
    team_name: str,
    player_names: List[str],
    captain_name: str,
    vice_captain_name: str,
) -> Dict[str, Any]:
    if is_fantasy_locked(match, state):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Fantasy team lock is active (teams lock after over {FANTASY_SCORING_RULES['lock_after_overs']} of innings 1).",
        )

    cleaned_name = team_name.strip()
    if len(cleaned_name) < 2:
        raise HTTPException(status_code=422, detail="Team name must be at least 2 characters.")

    unique_players = [p.strip() for p in player_names if p and p.strip()]
    if len(unique_players) != FANTASY_SCORING_RULES["team_size"]:
        raise HTTPException(status_code=422, detail=f"You must select exactly {FANTASY_SCORING_RULES['team_size']} players.")
    if len(set(unique_players)) != FANTASY_SCORING_RULES["team_size"]:
        raise HTTPException(status_code=422, detail="Duplicate players are not allowed in a playing XI.")

    catalog = {p["name"]: p for p in list_match_players(match)}
    invalid = [p for p in unique_players if p not in catalog]
    if invalid:
        raise HTTPException(status_code=422, detail=f"Invalid player(s) selected: {', '.join(invalid)}.")

    if captain_name not in unique_players:
        raise HTTPException(status_code=422, detail="Captain must be one of the 11 selected players.")
    if vice_captain_name not in unique_players:
        raise HTTPException(status_code=422, detail="Vice-captain must be one of the 11 selected players.")
    if captain_name == vice_captain_name:
        raise HTTPException(status_code=422, detail="Captain and vice-captain must be different players.")

    team = (
        db.query(FantasyTeam)
        .filter(
            FantasyTeam.user_id == user.id,
            FantasyTeam.match_id == match.id,
            FantasyTeam.cycle == match.current_cycle,
        )
        .first()
    )
    now = datetime.now(timezone.utc)
    if team is None:
        team = FantasyTeam(
            user_id=user.id,
            match_id=match.id,
            cycle=match.current_cycle,
            team_name=cleaned_name,
            captain_name=captain_name,
            vice_captain_name=vice_captain_name,
            is_demo_scoring=((match.provider or "demo") == "demo"),
            total_points=0.0,
            created_at=now,
            updated_at=now,
        )
        db.add(team)
        db.flush()
    else:
        team.team_name = cleaned_name
        team.captain_name = captain_name
        team.vice_captain_name = vice_captain_name
        team.updated_at = now
        db.query(FantasyTeamPlayer).filter(FantasyTeamPlayer.fantasy_team_id == team.id).delete()
        db.flush()

    for pname in unique_players:
        meta = catalog[pname]
        db.add(
            FantasyTeamPlayer(
                fantasy_team_id=team.id,
                player_name=pname,
                team=meta["team"],
                role=meta["role"],
                is_captain=(pname == captain_name),
                is_vice_captain=(pname == vice_captain_name),
            )
        )
    db.commit()
    recalculate_fantasy_teams(db, match.id, match.current_cycle)
    db.refresh(team)
    return serialize_fantasy_team(db, team, state, match)


def serialize_fantasy_team(db: Session, team: FantasyTeam, state: Dict[str, Any], match: Match) -> Dict[str, Any]:
    totals = _player_totals_map(db, team.match_id, team.cycle)
    cap_mult = FANTASY_SCORING_RULES["captain_multiplier"]
    vc_mult = FANTASY_SCORING_RULES["vice_captain_multiplier"]
    players_out = []
    for p in team.players:
        base = totals.get(p.player_name, 0.0)
        mult = cap_mult if p.is_captain else (vc_mult if p.is_vice_captain else 1.0)
        players_out.append(
            {
                "name": p.player_name,
                "team": p.team,
                "role": p.role,
                "is_captain": p.is_captain,
                "is_vice_captain": p.is_vice_captain,
                "base_points": round(base, 1),
                "multiplier": mult,
                "effective_points": round(base * mult, 1),
            }
        )
    return {
        "id": team.id,
        "user_id": team.user_id,
        "match_id": team.match_id,
        "cycle": team.cycle,
        "team_name": team.team_name,
        "captain_name": team.captain_name,
        "vice_captain_name": team.vice_captain_name,
        "is_demo_scoring": team.is_demo_scoring,
        "scoring_label": "Demo Match Fantasy Scoring" if team.is_demo_scoring else "Official Match Fantasy Scoring",
        "locked": is_fantasy_locked(match, state),
        "total_points": team.total_points,
        "players": players_out,
    }


def get_fantasy_leaderboard(db: Session, match: Match) -> List[Dict[str, Any]]:
    recalculate_fantasy_teams(db, match.id, match.current_cycle)
    rows = (
        db.query(FantasyTeam, User.name)
        .join(User, User.id == FantasyTeam.user_id)
        .filter(FantasyTeam.match_id == match.id, FantasyTeam.cycle == match.current_cycle)
        .order_by(FantasyTeam.total_points.desc(), FantasyTeam.team_name.asc())
        .all()
    )
    return [
        {
            "rank": idx,
            "team_id": team.id,
            "user_id": team.user_id,
            "username": uname,
            "team_name": team.team_name,
            "captain_name": team.captain_name,
            "vice_captain_name": team.vice_captain_name,
            "total_points": team.total_points,
            "is_demo_scoring": team.is_demo_scoring,
        }
        for idx, (team, uname) in enumerate(rows, start=1)
    ]
