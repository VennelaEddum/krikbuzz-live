"""Advanced cricket analytics, player statistics persistence, and player-vs-player comparison.

Every number is computed directly from persisted Ball records.
For match_id='demo', responses explicitly flag is_demo_data=True.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.models.player_stats import PlayerStatistics
from app.services.cricket_engine import LEGAL_TYPES, calc_run_rate, format_overs, get_roster


def player_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


def compute_match_analytics(match: Match, balls: List[Ball], state: Dict[str, Any]) -> Dict[str, Any]:
    """Compute batting, bowling (including maidens), RPO, progression, wickets, partnerships."""
    is_demo = (match.provider or "demo") == "demo"
    ordered = sorted(balls, key=lambda b: int(b.seq))

    # Per-innings progression, runs per over, wickets timeline, partnerships
    runs_per_over: List[Dict[str, Any]] = []
    score_progression: List[Dict[str, Any]] = []
    wickets_timeline: List[Dict[str, Any]] = []
    partnerships: List[Dict[str, Any]] = []

    # Batting & bowling detailed trackers across the whole match
    batting_map: Dict[str, Dict[str, Any]] = {}
    bowling_map: Dict[str, Dict[str, Any]] = {}
    bowler_over_runs: Dict[tuple[int, int, str], list[int]] = defaultdict(list)

    team_a_batters, _ = get_roster(match.team_a, True)
    team_b_batters, _ = get_roster(match.team_b, False)
    team_lookup: Dict[str, str] = {}
    for p in team_a_batters:
        team_lookup[p] = match.team_a
    for p in team_b_batters:
        team_lookup[p] = match.team_b

    for inn_num in (1, 2):
        inn_balls = [b for b in ordered if int(b.innings) == inn_num]
        if not inn_balls:
            continue
        inn_team = match.team_a if inn_num == 1 else match.team_b
        cum_runs = 0
        cum_wkts = 0
        legal_count = 0
        over_agg: Dict[int, Dict[str, Any]] = defaultdict(lambda: {"runs": 0, "wickets": 0, "fours": 0, "sixes": 0, "legal": 0})

        # Partnership tracking
        p_runs = 0
        p_balls = 0
        p_batters = [inn_balls[0].striker, inn_balls[0].non_striker]

        for b in inn_balls:
            dt = b.delivery_type or "legal"
            runs = int(b.runs or 0)
            extras = int(b.extras or 0)
            total = int(b.total_runs or (runs + extras))
            ov = int(b.over_number)

            cum_runs += total
            p_runs += total
            over_agg[ov]["runs"] += total
            if dt in ("legal", "no_ball"):
                if runs == 4:
                    over_agg[ov]["fours"] += 1
                elif runs == 6:
                    over_agg[ov]["sixes"] += 1

            is_legal = dt in LEGAL_TYPES
            if is_legal:
                legal_count += 1
                over_agg[ov]["legal"] += 1
                p_balls += 1

            # Batter detail
            bat = batting_map.setdefault(
                b.striker,
                {
                    "player_id": player_slug(b.striker),
                    "name": b.striker,
                    "team": inn_team,
                    "runs": 0,
                    "balls": 0,
                    "fours": 0,
                    "sixes": 0,
                    "dot_balls": 0,
                    "times_out": 0,
                },
            )
            if dt != "wide":
                bat["balls"] += 1
                if dt in ("legal", "no_ball"):
                    bat["runs"] += runs
                    if runs == 4:
                        bat["fours"] += 1
                    elif runs == 6:
                        bat["sixes"] += 1
                    elif runs == 0:
                        bat["dot_balls"] += 1
                elif total == 0:
                    bat["dot_balls"] += 1

            # Bowler detail
            bowl = bowling_map.setdefault(
                b.bowler,
                {
                    "player_id": player_slug(b.bowler),
                    "name": b.bowler,
                    "team": match.team_b if inn_num == 1 else match.team_a,
                    "legal_balls": 0,
                    "runs": 0,
                    "wickets": 0,
                    "dots": 0,
                    "wides": 0,
                    "no_balls": 0,
                    "maidens": 0,
                },
            )
            bowler_runs_this_ball = total if dt in ("legal", "wide", "no_ball") else 0
            bowl["runs"] += bowler_runs_this_ball
            if dt == "wide":
                bowl["wides"] += extras
            elif dt == "no_ball":
                bowl["no_balls"] += 1
            elif is_legal:
                bowl["legal_balls"] += 1
                if total == 0 and not b.wicket:
                    bowl["dots"] += 1
                bowler_over_runs[(inn_num, ov, b.bowler)].append(bowler_runs_this_ball)

            if b.wicket:
                cum_wkts += 1
                over_agg[ov]["wickets"] += 1
                out_name = b.batsman_out or b.striker
                out_bat = batting_map.setdefault(
                    out_name,
                    {
                        "player_id": player_slug(out_name),
                        "name": out_name,
                        "team": inn_team,
                        "runs": 0, "balls": 0, "fours": 0, "sixes": 0, "dot_balls": 0, "times_out": 0,
                    },
                )
                out_bat["times_out"] += 1
                if (b.wicket_type or "") != "run out":
                    bowl["wickets"] += 1
                wickets_timeline.append(
                    {
                        "seq": b.seq,
                        "innings": inn_num,
                        "over": f"{b.over_number}.{b.ball_number}",
                        "wicket_number": cum_wkts,
                        "score": f"{cum_runs}/{cum_wkts}",
                        "runs_at_fall": cum_runs,
                        "batter": out_name,
                        "bowler": b.bowler,
                        "wicket_type": b.wicket_type or "out",
                    }
                )
                partnerships.append(
                    {
                        "innings": inn_num,
                        "wicket_number": cum_wkts,
                        "batters": [x for x in p_batters if x],
                        "runs": p_runs,
                        "balls": p_balls,
                        "active": False,
                    }
                )
                p_runs = 0
                p_balls = 0
                p_batters = [b.non_striker, ""]

            # Track active partner names cleanly
            for name in (b.striker, b.non_striker):
                if name and name not in p_batters and "" in p_batters:
                    p_batters[p_batters.index("")] = name

            # Record score progression snapshot at end of every legal over or final ball
            if (is_legal and legal_count % 6 == 0) or b is inn_balls[-1]:
                score_progression.append(
                    {
                        "seq": b.seq,
                        "innings": inn_num,
                        "team": inn_team,
                        "over": format_overs(legal_count),
                        "over_num": round(legal_count / 6.0, 2),
                        "runs": cum_runs,
                        "wickets": cum_wkts,
                        "run_rate": calc_run_rate(cum_runs, legal_count),
                    }
                )

        # Finalize active partnership for this innings
        if p_runs > 0 or p_balls > 0:
            partnerships.append(
                {
                    "innings": inn_num,
                    "wicket_number": cum_wkts + 1,
                    "batters": [x for x in p_batters if x],
                    "runs": p_runs,
                    "balls": p_balls,
                    "active": (inn_num == state.get("current_innings") and state.get("status") != "completed"),
                }
            )

        for ov_idx in sorted(over_agg.keys()):
            d = over_agg[ov_idx]
            runs_per_over.append(
                {
                    "innings": inn_num,
                    "over": ov_idx,
                    "label": f"I{inn_num} O{ov_idx}",
                    "runs": d["runs"],
                    "wickets": d["wickets"],
                    "fours": d["fours"],
                    "sixes": d["sixes"],
                    "completed": d["legal"] >= 6,
                }
            )

    # Calculate maidens (6 legal balls in an over with 0 bowler-conceded runs)
    for (inn_num, ov, bw_name), ball_runs in bowler_over_runs.items():
        if len(ball_runs) == 6 and sum(ball_runs) == 0:
            if bw_name in bowling_map:
                bowling_map[bw_name]["maidens"] += 1

    batting_analytics = []
    for item in batting_map.values():
        balls_f = item["balls"]
        sr = round((item["runs"] / balls_f) * 100.0, 2) if balls_f > 0 else 0.0
        dot_pct = round((item["dot_balls"] / balls_f) * 100.0, 1) if balls_f > 0 else 0.0
        batting_analytics.append(
            {
                **item,
                "strike_rate": sr,
                "dot_ball_pct": dot_pct,
                "average": round(item["runs"] / item["times_out"], 2) if item["times_out"] > 0 else float(item["runs"]),
            }
        )
    batting_analytics.sort(key=lambda x: (-x["runs"], x["balls"]))

    bowling_analytics = []
    for item in bowling_map.values():
        lb = item["legal_balls"]
        econ = round(item["runs"] / (lb / 6.0), 2) if lb > 0 else 0.0
        bowling_analytics.append(
            {
                **item,
                "overs": format_overs(lb),
                "economy": econ,
            }
        )
    bowling_analytics.sort(key=lambda x: (-x["wickets"], x["runs"]))

    return {
        "match_id": match.id,
        "is_demo_data": is_demo,
        "data_source": "demo_simulator" if is_demo else (match.provider or "external"),
        "team_a": match.team_a,
        "team_b": match.team_b,
        "team_a_short": match.team_a_short,
        "team_b_short": match.team_b_short,
        "current_innings": state["current_innings"],
        "run_rate": state["run_rate"],
        "required_run_rate": state["required_run_rate"],
        "batting_analytics": batting_analytics,
        "bowling_analytics": bowling_analytics,
        "runs_per_over": runs_per_over,
        "score_progression": score_progression,
        "wickets_timeline": wickets_timeline,
        "partnerships": partnerships,
    }


def sync_player_statistics(db: Session, match: Match, balls: List[Ball], state: Dict[str, Any]) -> None:
    """Persist derived PlayerStatistics rows for this match cycle."""
    analytics = compute_match_analytics(match, balls, state)
    bat_by_key = {b["player_id"]: b for b in analytics["batting_analytics"]}
    bowl_by_key = {b["player_id"]: b for b in analytics["bowling_analytics"]}
    all_keys = set(bat_by_key.keys()) | set(bowl_by_key.keys())

    existing_rows = {
        r.player_key: r
        for r in db.query(PlayerStatistics)
        .filter(PlayerStatistics.match_id == match.id, PlayerStatistics.cycle == match.current_cycle)
        .all()
    }
    now = datetime.now(timezone.utc)

    for key in all_keys:
        bat = bat_by_key.get(key, {})
        bowl = bowl_by_key.get(key, {})
        row = existing_rows.get(key)
        if row is None:
            row = PlayerStatistics(
                match_id=match.id,
                cycle=match.current_cycle,
                player_key=key,
                player_name=bat.get("name") or bowl.get("name") or key,
                team=bat.get("team") or bowl.get("team") or match.team_a,
                is_demo_data=((match.provider or "demo") == "demo"),
            )
            db.add(row)
        row.runs = int(bat.get("runs", 0))
        row.balls_faced = int(bat.get("balls", 0))
        row.fours = int(bat.get("fours", 0))
        row.sixes = int(bat.get("sixes", 0))
        row.dot_balls_faced = int(bat.get("dot_balls", 0))
        row.times_out = int(bat.get("times_out", 0))
        row.legal_balls_bowled = int(bowl.get("legal_balls", 0))
        row.runs_conceded = int(bowl.get("runs", 0))
        row.wickets = int(bowl.get("wickets", 0))
        row.maidens = int(bowl.get("maidens", 0))
        row.dot_balls_bowled = int(bowl.get("dots", 0))
        row.wides = int(bowl.get("wides", 0))
        row.no_balls = int(bowl.get("no_balls", 0))
        row.updated_at = now
    db.commit()


def list_match_players(match: Match) -> List[Dict[str, Any]]:
    batters_a, bowlers_a = get_roster(match.team_a, True)
    batters_b, bowlers_b = get_roster(match.team_b, False)
    players: List[Dict[str, Any]] = []
    for team, batters, bowlers in (
        (match.team_a, batters_a, bowlers_a),
        (match.team_b, batters_b, bowlers_b),
    ):
        bowler_set = set(bowlers)
        for idx, name in enumerate(batters):
            if name in bowler_set and idx < 6:
                role = "all_rounder"
            elif name in bowler_set:
                role = "bowler"
            else:
                role = "batter"
            players.append(
                {
                    "id": player_slug(name),
                    "name": name,
                    "team": team,
                    "role": role,
                    "is_demo_data": ((match.provider or "demo") == "demo"),
                }
            )
    return players


def get_player_stats_by_identifier(
    db: Session, match: Match, balls: List[Ball], identifier: str
) -> Optional[Dict[str, Any]]:
    """Fetch real derived stats for a player by numeric ID, slug, or display name."""
    catalog = {p["id"]: p for p in list_match_players(match)}
    target_key = player_slug(identifier)

    # Check if caller passed numeric PlayerStatistics.id
    if str(identifier).isdigit():
        row = db.query(PlayerStatistics).filter(PlayerStatistics.id == int(identifier)).first()
        if row:
            target_key = row.player_key

    meta = catalog.get(target_key)
    if meta is None:
        # Fuzzy substring fallback? Keep strict exact slug first; allow exact case-insensitive name
        for k, v in catalog.items():
            if v["name"].lower() == identifier.strip().lower():
                target_key = k
                meta = v
                break
    if meta is None:
        return None

    ordered = sorted(balls, key=lambda b: int(b.seq))
    bat_runs = bat_balls = fours = sixes = dot_faced = times_out = 0
    bowl_legal = bowl_runs = bowl_wkts = bowl_dots = wides = no_balls = 0
    over_runs: Dict[tuple[int, int], list[int]] = defaultdict(list)
    name = meta["name"]

    for b in ordered:
        dt = b.delivery_type or "legal"
        runs = int(b.runs or 0)
        extras = int(b.extras or 0)
        total = int(b.total_runs or (runs + extras))

        if b.striker == name and dt != "wide":
            bat_balls += 1
            if dt in ("legal", "no_ball"):
                bat_runs += runs
                if runs == 4:
                    fours += 1
                elif runs == 6:
                    sixes += 1
                elif runs == 0:
                    dot_faced += 1
            elif total == 0:
                dot_faced += 1

        if b.wicket and (b.batsman_out or b.striker) == name:
            times_out += 1

        if b.bowler == name:
            conceded = total if dt in ("legal", "wide", "no_ball") else 0
            bowl_runs += conceded
            if dt == "wide":
                wides += extras
            elif dt == "no_ball":
                no_balls += 1
            elif dt in LEGAL_TYPES:
                bowl_legal += 1
                if total == 0 and not b.wicket:
                    bowl_dots += 1
                over_runs[(b.innings, b.over_number)].append(conceded)
            if b.wicket and (b.wicket_type or "") != "run out":
                bowl_wkts += 1

    maidens = sum(1 for arr in over_runs.values() if len(arr) == 6 and sum(arr) == 0)
    has_data = (bat_balls > 0 or bowl_legal > 0 or wides > 0 or no_balls > 0)

    return {
        "player_id": meta["id"],
        "name": name,
        "team": meta["team"],
        "role": meta["role"],
        "match_id": match.id,
        "is_demo_data": ((match.provider or "demo") == "demo"),
        "has_data": has_data,
        "batting": {
            "runs": bat_runs,
            "balls": bat_balls,
            "fours": fours,
            "sixes": sixes,
            "dot_balls": dot_faced,
            "times_out": times_out,
            "average": round(bat_runs / times_out, 2) if times_out > 0 else (float(bat_runs) if bat_balls > 0 else None),
            "strike_rate": round((bat_runs / bat_balls) * 100.0, 2) if bat_balls > 0 else None,
            "dot_ball_pct": round((dot_faced / bat_balls) * 100.0, 1) if bat_balls > 0 else None,
        },
        "bowling": {
            "overs": format_overs(bowl_legal),
            "legal_balls": bowl_legal,
            "runs": bowl_runs,
            "wickets": bowl_wkts,
            "maidens": maidens,
            "dots": bowl_dots,
            "wides": wides,
            "no_balls": no_balls,
            "economy": round(bowl_runs / (bowl_legal / 6.0), 2) if bowl_legal > 0 else None,
        },
    }


def compute_head_to_head(balls: List[Ball], p1_name: str, p2_name: str) -> Dict[str, Any]:
    """Compute real batter-vs-bowler encounters directly from stored ball events."""
    def _matchup(batter: str, bowler: str) -> Dict[str, Any]:
        faced = runs = fours = sixes = outs = 0
        for b in balls:
            if b.striker == batter and b.bowler == bowler and (b.delivery_type or "legal") != "wide":
                faced += 1
                if (b.delivery_type or "legal") in ("legal", "no_ball"):
                    runs += int(b.runs or 0)
                    if int(b.runs or 0) == 4:
                        fours += 1
                    elif int(b.runs or 0) == 6:
                        sixes += 1
                if b.wicket and (b.wicket_type or "") != "run out":
                    outs += 1
        return {
            "batter": batter,
            "bowler": bowler,
            "balls": faced,
            "runs": runs,
            "fours": fours,
            "sixes": sixes,
            "dismissals": outs,
            "strike_rate": round((runs / faced) * 100.0, 2) if faced > 0 else None,
        }

    m1 = _matchup(p1_name, p2_name)
    m2 = _matchup(p2_name, p1_name)
    return {
        "available": (m1["balls"] > 0 or m2["balls"] > 0),
        "encounters": [m for m in (m1, m2) if m["balls"] > 0],
    }
