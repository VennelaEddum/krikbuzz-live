"""AI & deterministic match summary service with DB caching and deduplication."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models.ball import Ball
from app.models.match import Match
from app.models.summary import MatchSummary
from app.models.win_probability import WinProbabilitySnapshot

logger = logging.getLogger(__name__)


def _serialize_summary(row: MatchSummary) -> Dict[str, Any]:
    ts = row.created_at
    ts_str = ts.isoformat() if ts.tzinfo else ts.replace(tzinfo=timezone.utc).isoformat()
    if ts_str.endswith("+00:00"):
        ts_str = ts_str[:-6] + "Z"
    try:
        facts = json.loads(row.facts_json or "{}")
    except json.JSONDecodeError:
        facts = {}
    return {
        "type": "match_summary",
        "id": row.id,
        "match_id": row.match_id,
        "cycle": row.cycle,
        "summary_type": row.summary_type,
        "innings": row.innings,
        "over_number": row.over_number,
        "title": row.title,
        "narrative": row.narrative,
        "facts": facts,
        "is_ai_generated": row.is_ai_generated,
        "source": row.source,
        "created_at": ts_str,
    }


def _find_turning_points(db: Session, match: Match, balls: List[Ball]) -> List[Dict[str, Any]]:
    points: List[Dict[str, Any]] = []
    snaps = (
        db.query(WinProbabilitySnapshot)
        .filter(WinProbabilitySnapshot.match_id == match.id, WinProbabilitySnapshot.cycle == match.current_cycle)
        .order_by(WinProbabilitySnapshot.seq.asc())
        .all()
    )
    ball_by_seq = {b.seq: b for b in balls}
    for i in range(1, len(snaps)):
        delta = abs(snaps[i].team_a_prob - snaps[i - 1].team_a_prob)
        b = ball_by_seq.get(snaps[i].seq)
        if delta >= 6.0 or (b is not None and b.wicket):
            points.append(
                {
                    "seq": snaps[i].seq,
                    "over": f"{b.over_number}.{b.ball_number}" if b else snaps[i].overs,
                    "swing_pct": round(delta, 1),
                    "event": (
                        f"Wicket: {b.batsman_out or b.striker} ({b.wicket_type})"
                        if b and b.wicket
                        else f"Big shift ({snaps[i].explanation})"
                    ),
                }
            )
    points.sort(key=lambda x: -x["swing_pct"])
    return points[:5]


def _build_facts(db: Session, match: Match, balls: List[Ball], state: Dict[str, Any], summary_type: str, innings: int, over_number: int) -> tuple[str, Dict[str, Any], str]:
    top_bat = max(state.get("_all_batters", []), key=lambda b: b.get("runs", 0), default=None)
    top_bowl = max(state.get("_all_bowlers", []), key=lambda b: (b.get("wickets", 0), -b.get("runs", 0)), default=None)
    turning_points = _find_turning_points(db, match, balls)

    if summary_type == "over":
        ov_balls = [b for b in balls if b.innings == innings and b.over_number == over_number]
        runs = sum(int(b.total_runs or 0) for b in ov_balls)
        wkts = sum(1 for b in ov_balls if b.wicket)
        title = f"Over {over_number} Summary (Innings {innings})"
        facts = {"innings": innings, "over": over_number, "runs": runs, "wickets": wkts, "score": f"{state['total_runs']}/{state['total_wickets']}"}
        fallback = f"Over {over_number} produced {runs} run{'s' if runs != 1 else ''} and {wkts} wicket{'s' if wkts != 1 else ''}. Score stands at {state['total_runs']}/{state['total_wickets']} ({state['overs']} overs)."
        return title, facts, fallback

    if summary_type == "final":
        title = f"Final Match Summary — {match.team_a} vs {match.team_b}"
        facts = {
            "result": state.get("result"),
            "innings_summaries": state.get("innings_summaries", []),
            "top_batter": top_bat,
            "top_bowler": top_bowl,
            "turning_points": turning_points,
        }
        res_txt = state.get("result") or "Match concluded."
        bat_txt = f" Top scorer: {top_bat['name']} ({top_bat['runs']} off {top_bat['balls']})." if top_bat else ""
        bowl_txt = f" Best bowler: {top_bowl['name']} ({top_bowl['wickets']}/{top_bowl['runs']})." if top_bowl else ""
        return title, facts, f"{res_txt}{bat_txt}{bowl_txt}"

    # Current innings / turning points summary
    title = f"Innings {innings} Summary — {state['batting_team']}"
    facts = {
        "innings": innings,
        "score": f"{state['total_runs']}/{state['total_wickets']}",
        "overs": state["overs"],
        "run_rate": state["run_rate"],
        "target": state.get("target"),
        "top_batter": top_bat,
        "top_bowler": top_bowl,
        "turning_points": turning_points,
    }
    bat_txt = f" {top_bat['name']} leads with {top_bat['runs']} ({top_bat['balls']})." if top_bat and top_bat.get("balls", 0) > 0 else ""
    bowl_txt = f" {top_bowl['name']} has {top_bowl['wickets']}/{top_bowl['runs']}." if top_bowl and top_bowl.get("wickets", 0) > 0 else ""
    tp_txt = f" Key turning point at over {turning_points[0]['over']} ({turning_points[0]['event']})." if turning_points else ""
    fallback = f"{state['batting_team']} are {state['total_runs']}/{state['total_wickets']} in {state['overs']} overs (RR {state['run_rate']}).{bat_txt}{bowl_txt}{tp_txt}"
    return title, facts, fallback


async def _generate_narrative_with_gemini(title: str, facts: Dict[str, Any], fallback: str) -> tuple[str, bool, str]:
    if not settings.gemini_api_key:
        return fallback, False, "deterministic_fallback"
    prompt = (
        "Write a crisp 2-sentence cricket match summary strictly from the FACTS JSON below. "
        "Do NOT invent any score, player, wicket, or event.\n"
        f"TITLE: {title}\nFACTS: {json.dumps(facts)}"
    )
    try:
        from google import genai  # type: ignore

        def _call() -> str:
            client = genai.Client(api_key=settings.gemini_api_key)
            resp = client.models.generate_content(model=settings.gemini_model, contents=prompt)
            return (resp.text or "").strip()

        txt = await asyncio.wait_for(asyncio.to_thread(_call), timeout=6.0)
        if txt:
            return txt[:600], True, "gemini"
    except Exception as exc:
        logger.debug("Gemini summary fallback triggered: %s", exc)
    return fallback, False, "deterministic_fallback"


async def generate_and_cache_summary(
    db: Session,
    match: Match,
    balls: List[Ball],
    state: Dict[str, Any],
    summary_type: str = "innings",
    innings: int = 1,
    over_number: int = -1,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Generate a cached summary (idempotent per match/cycle/type/innings/over)."""
    existing = (
        db.query(MatchSummary)
        .filter(
            MatchSummary.match_id == match.id,
            MatchSummary.cycle == match.current_cycle,
            MatchSummary.summary_type == summary_type,
            MatchSummary.innings == innings,
            MatchSummary.over_number == over_number,
        )
        .first()
    )
    if existing and not force_refresh:
        return _serialize_summary(existing)

    title, facts, fallback = _build_facts(db, match, balls, state, summary_type, innings, over_number)
    narrative, is_ai, source = await _generate_narrative_with_gemini(title, facts, fallback)

    if existing:
        existing.title = title
        existing.narrative = narrative
        existing.facts_json = json.dumps(facts)
        existing.is_ai_generated = is_ai
        existing.source = source
        db.commit()
        db.refresh(existing)
        return _serialize_summary(existing)

    row = MatchSummary(
        match_id=match.id,
        cycle=match.current_cycle,
        summary_type=summary_type,
        innings=innings,
        over_number=over_number,
        title=title,
        narrative=narrative,
        facts_json=json.dumps(facts),
        is_ai_generated=is_ai,
        source=source,
    )
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(MatchSummary)
            .filter(
                MatchSummary.match_id == match.id,
                MatchSummary.cycle == match.current_cycle,
                MatchSummary.summary_type == summary_type,
                MatchSummary.innings == innings,
                MatchSummary.over_number == over_number,
            )
            .first()
        )
        assert existing is not None
        return _serialize_summary(existing)
    return _serialize_summary(row)


def list_summaries(db: Session, match_id: str, cycle: int, limit: int = 30) -> List[Dict[str, Any]]:
    rows = (
        db.query(MatchSummary)
        .filter(MatchSummary.match_id == match_id, MatchSummary.cycle == cycle)
        .order_by(MatchSummary.id.desc())
        .limit(limit)
        .all()
    )
    return [_serialize_summary(r) for r in rows]
