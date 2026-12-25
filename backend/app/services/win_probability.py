"""Deterministic statistical baseline Win Probability engine.

IMPORTANT:
- Uses transparent cricket resource & run-rate math (no LLM invention).
- Explicitly reports model_type='deterministic_baseline' and an uncertainty band.
- Does NOT claim to be trained on historical datasets.
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, List

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.win_probability import WinProbabilitySnapshot

PAR_RPO = 8.2


def _sigmoid(z: float) -> float:
    if z >= 20:
        return 1.0
    if z <= -20:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def calculate_win_probability(state: Dict[str, Any]) -> Dict[str, Any]:
    """Compute live win probabilities for Team A and Team B purely from match state."""
    overs_limit = max(1, int(state.get("overs_limit", 20)))
    max_balls = overs_limit * 6
    innings = int(state.get("current_innings", 1))
    total_runs = int(state.get("total_runs", 0))
    total_wickets = int(state.get("total_wickets", 0))
    legal_balls = int(state.get("legal_balls", 0))
    crr = float(state.get("run_rate", 0.0))
    target = state.get("target")
    rrr = state.get("required_run_rate")
    status = state.get("status", "live")
    team_a = state.get("team_a", "Team A")
    team_b = state.get("team_b", "Team B")
    wickets_in_hand = max(0, 10 - total_wickets)
    balls_remaining = max(0, max_balls - legal_balls)

    # Match completed — exact 100/0 or 50/50 tie
    if status == "completed":
        result = (state.get("result") or "").lower()
        if "tied" in result:
            ta, tb = 50.0, 50.0
            explanation = "Match ended in a tie — probabilities locked at 50% / 50%."
        elif team_b.lower() in result:
            ta, tb = 0.0, 100.0
            explanation = f"{team_b} won the match."
        elif team_a.lower() in result:
            ta, tb = 100.0, 0.0
            explanation = f"{team_a} won the match."
        elif target is not None and total_runs >= int(target):
            ta, tb = 0.0, 100.0
            explanation = f"{team_b} chased down the target of {target}."
        else:
            ta, tb = 100.0, 0.0
            explanation = f"{team_a} successfully defended the target."
        return {
            "team_a_prob": ta,
            "team_b_prob": tb,
            "uncertainty": 0.0,
            "explanation": explanation,
            "model_type": "deterministic_baseline",
            "factors": {
                "innings": innings,
                "score": f"{total_runs}/{total_wickets}",
                "wickets_in_hand": wickets_in_hand,
                "balls_remaining": balls_remaining,
                "crr": round(crr, 2),
                "rrr": round(float(rrr), 2) if rrr is not None else None,
                "target": target,
            },
        }

    # Innings 1: compare resource-adjusted projected score vs T20 par score
    if innings == 1:
        progress = min(1.0, legal_balls / max_balls)
        par_score = overs_limit * PAR_RPO
        # Blend current scoring rate with par rate early so ball 1 doesn't cause wild swings
        blended_rpo = (crr * progress) + (PAR_RPO * (1.0 - progress))
        # Adjust remaining scoring capacity for wickets already lost
        wicket_multiplier = 0.55 + 0.45 * (wickets_in_hand / 10.0)
        projected = total_runs + (balls_remaining / 6.0) * blended_rpo * wicket_multiplier
        z_a = (projected - par_score) / 28.0
        raw_a = _sigmoid(z_a) * 100.0
        ta = round(max(10.0, min(90.0, raw_a)), 1)
        tb = round(100.0 - ta, 1)
        uncertainty = round(max(12.0, 26.0 - 12.0 * progress), 1)
        explanation = (
            f"1st innings projection for {team_a}: ~{round(projected)} vs par {round(par_score)} "
            f"({wickets_in_hand} wkts in hand, CRR {crr:.2f})."
        )
        return {
            "team_a_prob": ta,
            "team_b_prob": tb,
            "uncertainty": uncertainty,
            "explanation": explanation,
            "model_type": "deterministic_baseline",
            "factors": {
                "innings": 1,
                "projected_score": round(projected),
                "par_score": round(par_score),
                "wickets_in_hand": wickets_in_hand,
                "balls_remaining": balls_remaining,
                "crr": round(crr, 2),
                "rrr": None,
                "target": None,
            },
        }

    # Innings 2: chase probability based on runs needed, balls left, wickets in hand, RRR vs CRR
    target_val = int(target or (total_runs + 1))
    runs_needed = max(0, target_val - total_runs)
    if runs_needed <= 0:
        return {
            "team_a_prob": 0.0,
            "team_b_prob": 100.0,
            "uncertainty": 0.0,
            "explanation": f"{team_b} reached the target of {target_val}.",
            "model_type": "deterministic_baseline",
            "factors": {"innings": 2, "runs_needed": 0, "balls_remaining": balls_remaining, "wickets_in_hand": wickets_in_hand, "target": target_val},
        }
    if balls_remaining <= 0 or wickets_in_hand <= 0:
        return {
            "team_a_prob": 100.0,
            "team_b_prob": 0.0,
            "uncertainty": 0.0,
            "explanation": f"{team_a} defended {target_val - 1}; chase ended {runs_needed} runs short.",
            "model_type": "deterministic_baseline",
            "factors": {"innings": 2, "runs_needed": runs_needed, "balls_remaining": balls_remaining, "wickets_in_hand": wickets_in_hand, "target": target_val},
        }

    rrr_val = float(rrr) if rrr is not None else (runs_needed / (balls_remaining / 6.0))
    progress = min(1.0, legal_balls / max_balls)
    # Required rate pressure relative to wicket-adjusted achievable scoring rate
    achievable_rpo = PAR_RPO * (0.45 + 0.55 * (wickets_in_hand / 10.0))
    rate_gap = achievable_rpo - rrr_val
    momentum = max(-0.8, min(0.8, (crr - rrr_val) * 0.14))
    wicket_bonus = (wickets_in_hand - 5.0) * 0.22
    sharpness = 1.0 + 0.75 * progress
    z_b = (rate_gap * 0.42 + wicket_bonus + momentum) * sharpness
    raw_b = _sigmoid(z_b) * 100.0
    tb = round(max(2.0, min(98.0, raw_b)), 1)
    ta = round(100.0 - tb, 1)
    uncertainty = round(max(3.5, 18.0 * (1.0 - 0.75 * progress)), 1)

    if tb >= 60:
        edge = f"{team_b} ahead needing {runs_needed} off {balls_remaining} balls"
    elif ta >= 60:
        edge = f"{team_a} defending {runs_needed} needed off {balls_remaining} balls"
    else:
        edge = f"Tight chase: {runs_needed} needed off {balls_remaining} balls"
    explanation = f"{edge} (RRR {rrr_val:.2f} vs CRR {crr:.2f}, {wickets_in_hand} wkts left)."

    return {
        "team_a_prob": ta,
        "team_b_prob": tb,
        "uncertainty": uncertainty,
        "explanation": explanation,
        "model_type": "deterministic_baseline",
        "factors": {
            "innings": 2,
            "runs_needed": runs_needed,
            "balls_remaining": balls_remaining,
            "wickets_in_hand": wickets_in_hand,
            "crr": round(crr, 2),
            "rrr": round(rrr_val, 2),
            "target": target_val,
        },
    }


def record_win_probability_snapshot(db: Session, state: Dict[str, Any]) -> Dict[str, Any]:
    """Compute and idempotently persist a WinProbabilitySnapshot for the latest seq."""
    wp = calculate_win_probability(state)
    seq = int(state.get("latest_seq", 0))
    match_id = str(state["id"])
    cycle = int(state.get("current_cycle", 1))

    if seq > 0:
        existing = (
            db.query(WinProbabilitySnapshot)
            .filter(WinProbabilitySnapshot.match_id == match_id, WinProbabilitySnapshot.seq == seq)
            .first()
        )
        if existing is None:
            snap = WinProbabilitySnapshot(
                match_id=match_id,
                cycle=cycle,
                seq=seq,
                innings=int(state.get("current_innings", 1)),
                overs=str(state.get("overs", "0.0")),
                team_a_prob=wp["team_a_prob"],
                team_b_prob=wp["team_b_prob"],
                uncertainty=wp["uncertainty"],
                explanation=wp["explanation"],
                factors_json=json.dumps(wp["factors"]),
                model_type=wp["model_type"],
            )
            db.add(snap)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()

    return {
        "type": "win_probability_update",
        "match_id": match_id,
        "cycle": cycle,
        "seq": seq,
        "innings": int(state.get("current_innings", 1)),
        "overs": str(state.get("overs", "0.0")),
        **wp,
    }


def get_win_probability_timeline(db: Session, match_id: str, cycle: int, state: Dict[str, Any], limit: int = 120) -> Dict[str, Any]:
    rows = (
        db.query(WinProbabilitySnapshot)
        .filter(WinProbabilitySnapshot.match_id == match_id, WinProbabilitySnapshot.cycle == cycle)
        .order_by(WinProbabilitySnapshot.seq.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    current = calculate_win_probability(state)
    timeline: List[Dict[str, Any]] = [
        {
            "seq": r.seq,
            "innings": r.innings,
            "overs": r.overs,
            "team_a_prob": r.team_a_prob,
            "team_b_prob": r.team_b_prob,
            "uncertainty": r.uncertainty,
            "explanation": r.explanation,
            "model_type": r.model_type,
        }
        for r in rows
    ]
    return {
        "match_id": match_id,
        "team_a": state["team_a"],
        "team_b": state["team_b"],
        "team_a_short": state["team_a_short"],
        "team_b_short": state["team_b_short"],
        "current": {
            "seq": state.get("latest_seq", 0),
            "innings": state.get("current_innings", 1),
            "overs": state.get("overs", "0.0"),
            **current,
        },
        "timeline": timeline,
        "note": "Deterministic statistical baseline (no fabricated historical ML training data).",
    }
