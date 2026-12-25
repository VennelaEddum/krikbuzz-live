"""Unified match state builder supporting both demo Ball-derived matches and real provider snapshots."""
from __future__ import annotations

import json
from datetime import timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.services.cricket_engine import ball_to_dict, compute_match_state


def _iso_utc(dt) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    text = dt.isoformat()
    return text[:-6] + "Z" if text.endswith("+00:00") else text


def get_match_provenance(match: Match) -> Dict[str, Any]:
    """Return consistent provenance fields distinguishing demo, live, and delayed data."""
    provider = (getattr(match, "provider", None) or "demo").strip().lower()
    is_demo = provider == "demo"
    sync_status = getattr(match, "sync_status", None) or ("demo" if is_demo else "idle")
    has_bbb = bool(getattr(match, "has_ball_by_ball", is_demo))
    last_synced = _iso_utc(getattr(match, "last_synced_at", None))
    delay_note = getattr(match, "data_delay_note", None)
    if is_demo:
        data_source = "demo_simulator"
        source_label = "DEMO SIMULATOR"
    elif sync_status == "delayed":
        data_source = f"{provider}_delayed"
        source_label = f"{provider.upper()} (DELAYED)"
    else:
        data_source = provider
        source_label = f"{provider.upper()} DATA"

    return {
        "provider": provider,
        "external_match_id": getattr(match, "external_match_id", None),
        "match_format": getattr(match, "match_format", None) or "t20",
        "data_source": data_source,
        "source_label": source_label,
        "is_demo_data": is_demo,
        "has_ball_by_ball": has_bbb,
        "sync_status": sync_status,
        "last_synced_at": last_synced,
        "data_delay_note": delay_note,
        "scheduled_start": _iso_utc(getattr(match, "scheduled_start", None)),
    }


def _parse_external_snapshot(match: Match) -> Optional[Dict[str, Any]]:
    raw = getattr(match, "external_snapshot_json", None)
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except (TypeError, ValueError):
        return None


def build_match_state(db: Session, match: Match, balls: Optional[List[Ball]] = None) -> Dict[str, Any]:
    """Build complete match state dict without fabricating deliveries for real matches."""
    provenance = get_match_provenance(match)
    if balls is None:
        balls = (
            db.query(Ball)
            .filter(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
            .order_by(Ball.seq.asc())
            .all()
        )

    base = compute_match_state(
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

    if provenance["is_demo_data"]:
        base.update(provenance)
        return base

    snap = _parse_external_snapshot(match)
    if not snap:
        # No snapshot synced yet — return empty honest state with real metadata
        base.update(provenance)
        return base

    # Authoritative external provider scorecard merges cleanly into existing response contract.
    # Persisted real Ball rows (if any) supply recent_balls & latest_seq without fabricating balls.
    recent_serialized = [ball_to_dict(b) for b in balls[-12:]]
    latest_seq = int(balls[-1].seq) if balls else 0

    merged = dict(base)
    merged.update(
        {
            "status": snap.get("status", match.status),
            "current_innings": int(snap.get("current_innings", match.current_innings or 1)),
            "batting_team": snap.get("batting_team") or base["batting_team"],
            "bowling_team": snap.get("bowling_team") or base["bowling_team"],
            "total_runs": int(snap.get("total_runs", 0)),
            "total_wickets": int(snap.get("total_wickets", 0)),
            "legal_balls": int(snap.get("legal_balls", 0)),
            "overs": str(snap.get("overs", "0.0")),
            "completed_overs": int(snap.get("completed_overs", 0)),
            "current_over_number": int(snap.get("current_over_number", 0)),
            "run_rate": float(snap.get("run_rate", 0.0)),
            "target": snap.get("target"),
            "required_run_rate": snap.get("required_run_rate"),
            "balls_remaining": snap.get("balls_remaining"),
            "runs_needed": snap.get("runs_needed"),
            "result": snap.get("result"),
            "latest_seq": latest_seq,
            "extras_total": int(snap.get("extras_total", 0)),
            "extras_breakdown": snap.get("extras_breakdown") or base["extras_breakdown"],
            "total_fours": int(snap.get("total_fours", 0)),
            "total_sixes": int(snap.get("total_sixes", 0)),
            "striker": snap.get("striker"),
            "non_striker": snap.get("non_striker"),
            "current_bowler": snap.get("current_bowler"),
            "batting_card": snap.get("batting_card") if snap.get("batting_card") is not None else [],
            "bowling_card": snap.get("bowling_card") if snap.get("bowling_card") is not None else [],
            "innings_summaries": snap.get("innings_summaries") if snap.get("innings_summaries") is not None else [],
            "recent_balls": recent_serialized,
            "next_predictable_over": None,
            "last_over_summary": None,
        }
    )
    merged.update(provenance)
    return merged
