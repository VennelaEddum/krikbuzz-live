"""Deterministic, pure-function cricket engine.

Every scoreboard value, batting stat, bowling stat, strike rotation,
target, and run rate is derived solely from persisted Ball records.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

TEAM_ROSTERS: Dict[str, Dict[str, List[str]]] = {
    "Mumbai Mavericks": {
        "batters": [
            "R. Sharma", "I. Kishan", "S. Yadav", "T. Varma", "H. Pandya",
            "T. David", "R. Shepherd", "G. Coetzee", "P. Chawla", "J. Bumrah", "A. Madhwal",
        ],
        "bowlers": ["J. Bumrah", "G. Coetzee", "H. Pandya", "P. Chawla", "A. Madhwal"],
    },
    "Bengaluru Blazers": {
        "batters": [
            "V. Kohli", "F. du Plessis", "W. Jacks", "R. Patidar", "G. Maxwell",
            "C. Green", "D. Karthik", "S. Yadav Jr", "M. Siraj", "Y. Dayal", "L. Ferguson",
        ],
        "bowlers": ["M. Siraj", "L. Ferguson", "Y. Dayal", "G. Maxwell", "C. Green"],
    },
}

DEFAULT_BATTERS_A = [f"A. Player {i}" for i in range(1, 12)]
DEFAULT_BATTERS_B = [f"B. Player {i}" for i in range(1, 12)]
DEFAULT_BOWLERS_A = DEFAULT_BATTERS_A[-5:]
DEFAULT_BOWLERS_B = DEFAULT_BATTERS_B[-5:]

WICKET_TYPES = ["caught", "bowled", "lbw", "stumped", "caught & bowled", "run out"]
LEGAL_TYPES = {"legal", "bye", "leg_bye"}
ILLEGAL_TYPES = {"wide", "no_ball"}


def get_roster(team_name: str, is_team_a: bool) -> Tuple[List[str], List[str]]:
    entry = TEAM_ROSTERS.get(team_name)
    if entry:
        return list(entry["batters"]), list(entry["bowlers"])
    if is_team_a:
        return list(DEFAULT_BATTERS_A), list(DEFAULT_BOWLERS_A)
    return list(DEFAULT_BATTERS_B), list(DEFAULT_BOWLERS_B)


def format_overs(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def calc_run_rate(runs: int, legal_balls: int) -> float:
    if legal_balls <= 0:
        return 0.0
    return round(runs / (legal_balls / 6.0), 2)


def bucket_for_runs(runs: int) -> str:
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


@dataclass
class BatterLine:
    name: str
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    is_out: bool = False
    wicket_type: Optional[str] = None
    bowler: Optional[str] = None

    @property
    def strike_rate(self) -> float:
        if self.balls <= 0:
            return 0.0
        return round((self.runs / self.balls) * 100.0, 2)

    def to_dict(self, on_strike: bool = False, at_crease: bool = False) -> Dict[str, Any]:
        return {
            "name": self.name,
            "runs": self.runs,
            "balls": self.balls,
            "fours": self.fours,
            "sixes": self.sixes,
            "strike_rate": self.strike_rate,
            "is_out": self.is_out,
            "wicket_type": self.wicket_type,
            "bowler": self.bowler,
            "on_strike": on_strike,
            "at_crease": at_crease,
        }


@dataclass
class BowlerLine:
    name: str
    legal_balls: int = 0
    runs_conceded: int = 0
    wickets: int = 0
    wides: int = 0
    no_balls: int = 0
    dots: int = 0

    @property
    def overs(self) -> str:
        return format_overs(self.legal_balls)

    @property
    def economy(self) -> float:
        if self.legal_balls <= 0:
            return 0.0
        return round(self.runs_conceded / (self.legal_balls / 6.0), 2)

    def to_dict(self, is_current: bool = False) -> Dict[str, Any]:
        return {
            "name": self.name,
            "overs": self.overs,
            "legal_balls": self.legal_balls,
            "runs": self.runs_conceded,
            "wickets": self.wickets,
            "wides": self.wides,
            "no_balls": self.no_balls,
            "dots": self.dots,
            "economy": self.economy,
            "is_current": is_current,
        }


@dataclass
class InningsState:
    innings: int
    batting_team: str
    bowling_team: str
    batting_order: List[str]
    bowlers: List[str]
    total_runs: int = 0
    total_wickets: int = 0
    legal_balls: int = 0
    extras_total: int = 0
    extras_breakdown: Dict[str, int] = field(
        default_factory=lambda: {"wides": 0, "no_balls": 0, "byes": 0, "leg_byes": 0}
    )
    total_fours: int = 0
    total_sixes: int = 0
    striker: str = ""
    non_striker: str = ""
    next_batter_idx: int = 2
    current_bowler: str = ""
    prev_over_bowler: Optional[str] = None
    batters: Dict[str, BatterLine] = field(default_factory=dict)
    bowler_stats: Dict[str, BowlerLine] = field(default_factory=dict)
    over_runs: Dict[int, int] = field(default_factory=dict)
    over_balls: Dict[int, List[Any]] = field(default_factory=dict)
    started_overs: set[int] = field(default_factory=set)
    completed_overs_set: set[int] = field(default_factory=set)
    completed: bool = False

    def __post_init__(self) -> None:
        if not self.striker:
            self.striker = self.batting_order[0]
        if not self.non_striker:
            self.non_striker = self.batting_order[1]
        if not self.current_bowler:
            self.current_bowler = self.bowlers[0]
        self.batters.setdefault(self.striker, BatterLine(name=self.striker))
        self.batters.setdefault(self.non_striker, BatterLine(name=self.non_striker))
        self.bowler_stats.setdefault(self.current_bowler, BowlerLine(name=self.current_bowler))

    def apply_ball(self, b: Any, overs_limit: int) -> None:
        """Apply a single persisted ball (dict or ORM object) to this innings state."""
        delivery_type = _get(b, "delivery_type", "legal")
        runs = int(_get(b, "runs", 0))
        extras = int(_get(b, "extras", 0))
        total_runs = int(_get(b, "total_runs", runs + extras))
        wicket = bool(_get(b, "wicket", False))
        over_num = int(_get(b, "over_number", _get(b, "over", 0)))
        wicket_type = _get(b, "wicket_type", None)
        ball_striker = _get(b, "striker", "") or self.striker
        ball_non_striker = _get(b, "non_striker", "") or self.non_striker
        ball_bowler = _get(b, "bowler", "") or self.current_bowler
        batsman_out = _get(b, "batsman_out", None)

        # Ensure player lines exist
        self.striker = ball_striker
        self.non_striker = ball_non_striker
        self.current_bowler = ball_bowler

        batter = self.batters.setdefault(self.striker, BatterLine(name=self.striker))
        self.batters.setdefault(self.non_striker, BatterLine(name=self.non_striker))
        bowler = self.bowler_stats.setdefault(self.current_bowler, BowlerLine(name=self.current_bowler))

        # Track started over
        self.started_overs.add(over_num)
        self.over_runs[over_num] = self.over_runs.get(over_num, 0) + total_runs
        self.over_balls.setdefault(over_num, []).append(b)

        # Team totals
        self.total_runs += total_runs
        self.extras_total += extras

        # Extras breakdown & bowler runs conceded
        if delivery_type == "wide":
            self.extras_breakdown["wides"] += extras
            bowler.wides += extras
            bowler.runs_conceded += total_runs
        elif delivery_type == "no_ball":
            self.extras_breakdown["no_balls"] += extras
            bowler.no_balls += 1
            bowler.runs_conceded += total_runs
            batter.balls += 1
            batter.runs += runs
        elif delivery_type == "bye":
            self.extras_breakdown["byes"] += extras
            batter.balls += 1
            bowler.legal_balls += 1
            if total_runs == 0:
                bowler.dots += 1
        elif delivery_type == "leg_bye":
            self.extras_breakdown["leg_byes"] += extras
            batter.balls += 1
            bowler.legal_balls += 1
            if total_runs == 0:
                bowler.dots += 1
        else:  # legal delivery
            batter.balls += 1
            batter.runs += runs
            bowler.legal_balls += 1
            bowler.runs_conceded += runs
            if total_runs == 0 and not wicket:
                bowler.dots += 1

        # Boundaries (off the bat)
        if delivery_type in ("legal", "no_ball"):
            if runs == 4:
                batter.fours += 1
                self.total_fours += 1
            elif runs == 6:
                batter.sixes += 1
                self.total_sixes += 1

        # Legal ball progression
        is_legal = delivery_type in LEGAL_TYPES
        completed_over_now = False
        if is_legal:
            self.legal_balls += 1
            if self.legal_balls % 6 == 0:
                completed_over_now = True
                self.completed_overs_set.add(over_num)

        # Wicket handling
        if wicket:
            self.total_wickets += 1
            out_name = batsman_out or self.striker
            out_line = self.batters.setdefault(out_name, BatterLine(name=out_name))
            out_line.is_out = True
            out_line.wicket_type = wicket_type or "caught"
            if out_line.wicket_type != "run out":
                bowler.wickets += 1
                out_line.bowler = bowler.name

            # Bring next batter in
            if self.total_wickets < 10 and self.next_batter_idx < len(self.batting_order):
                new_batter = self.batting_order[self.next_batter_idx]
                self.next_batter_idx += 1
                self.batters.setdefault(new_batter, BatterLine(name=new_batter))
                if out_name == self.striker:
                    self.striker = new_batter
                else:
                    self.non_striker = new_batter

        # Strike rotation on odd runs (legal/no_ball off bat, or bye/leg_bye extras)
        rotate_for_runs = False
        if delivery_type in ("legal", "no_ball") and (runs % 2 == 1):
            rotate_for_runs = True
        elif delivery_type in ("bye", "leg_bye") and (extras % 2 == 1):
            rotate_for_runs = True
        elif delivery_type == "wide" and ((extras - 1) % 2 == 1):
            rotate_for_runs = True

        if rotate_for_runs and self.total_wickets < 10:
            self.striker, self.non_striker = self.non_striker, self.striker

        # End of over: rotate strike & switch bowler
        if completed_over_now:
            if self.total_wickets < 10:
                self.striker, self.non_striker = self.non_striker, self.striker
            self.prev_over_bowler = self.current_bowler
            next_idx = (self.legal_balls // 6) % len(self.bowlers)
            candidate = self.bowlers[next_idx]
            if candidate == self.prev_over_bowler and len(self.bowlers) > 1:
                candidate = self.bowlers[(next_idx + 1) % len(self.bowlers)]
            self.current_bowler = candidate
            self.bowler_stats.setdefault(self.current_bowler, BowlerLine(name=self.current_bowler))

        # Check innings end conditions
        if self.total_wickets >= 10 or self.legal_balls >= overs_limit * 6:
            self.completed = True

    def summary_dict(self) -> Dict[str, Any]:
        return {
            "innings": self.innings,
            "batting_team": self.batting_team,
            "bowling_team": self.bowling_team,
            "total_runs": self.total_runs,
            "total_wickets": self.total_wickets,
            "legal_balls": self.legal_balls,
            "overs": format_overs(self.legal_balls),
            "run_rate": calc_run_rate(self.total_runs, self.legal_balls),
            "extras_total": self.extras_total,
            "extras_breakdown": dict(self.extras_breakdown),
            "total_fours": self.total_fours,
            "total_sixes": self.total_sixes,
            "completed": self.completed,
        }


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def ball_to_dict(b: Any) -> Dict[str, Any]:
    ts = _get(b, "timestamp", None)
    ts_str = ts.isoformat() if hasattr(ts, "isoformat") else str(ts or "")
    if ts_str.endswith("+00:00"):
        ts_str = ts_str[:-6] + "Z"
    return {
        "type": "ball",
        "seq": int(_get(b, "seq", 0)),
        "match_id": str(_get(b, "match_id", "")),
        "innings": int(_get(b, "innings", 1)),
        "over": int(_get(b, "over_number", _get(b, "over", 0))),
        "ball": int(_get(b, "ball_number", _get(b, "ball", 0))),
        "runs": int(_get(b, "runs", 0)),
        "extras": int(_get(b, "extras", 0)),
        "total_runs": int(_get(b, "total_runs", 0)),
        "wicket": bool(_get(b, "wicket", False)),
        "delivery_type": str(_get(b, "delivery_type", "legal")),
        "striker": str(_get(b, "striker", "")),
        "non_striker": str(_get(b, "non_striker", "")),
        "bowler": str(_get(b, "bowler", "")),
        "batsman_out": _get(b, "batsman_out", None),
        "wicket_type": _get(b, "wicket_type", None),
        "timestamp": ts_str,
        "commentary": str(_get(b, "commentary", "")),
    }


def compute_match_state(
    team_a: str,
    team_b: str,
    overs_limit: int,
    balls: List[Any],
    match_id: str = "demo",
    status: str = "live",
    venue: str = "Krikbuzz Arena, Mumbai",
    current_cycle: int = 1,
    team_a_short: str = "MUM",
    team_b_short: str = "BLR",
) -> Dict[str, Any]:
    """Compute complete authoritative match state purely from ordered balls."""
    batters_a, bowlers_a = get_roster(team_a, True)
    batters_b, bowlers_b = get_roster(team_b, False)

    inn1 = InningsState(
        innings=1,
        batting_team=team_a,
        bowling_team=team_b,
        batting_order=batters_a,
        bowlers=bowlers_b,
    )
    inn2 = InningsState(
        innings=2,
        batting_team=team_b,
        bowling_team=team_a,
        batting_order=batters_b,
        bowlers=bowlers_a,
    )

    ordered = sorted(balls, key=lambda x: int(_get(x, "seq", 0)))
    latest_seq = int(_get(ordered[-1], "seq", 0)) if ordered else 0

    inn1_balls = [b for b in ordered if int(_get(b, "innings", 1)) == 1]
    inn2_balls = [b for b in ordered if int(_get(b, "innings", 1)) == 2]

    for b in inn1_balls:
        inn1.apply_ball(b, overs_limit)

    target: Optional[int] = None
    if inn1.completed or inn2_balls:
        target = inn1.total_runs + 1

    for b in inn2_balls:
        inn2.apply_ball(b, overs_limit)
        if target is not None and inn2.total_runs >= target:
            inn2.completed = True

    active_inn = inn2 if (inn1.completed or inn2_balls) else inn1
    current_innings = active_inn.innings

    # Result calculation
    result: Optional[str] = None
    derived_status = status
    balls_remaining: Optional[int] = None
    runs_needed: Optional[int] = None
    required_run_rate: Optional[float] = None

    if current_innings == 2 and target is not None:
        max_balls = overs_limit * 6
        balls_remaining = max(0, max_balls - inn2.legal_balls)
        runs_needed = max(0, target - inn2.total_runs)
        if inn2.total_runs >= target:
            wkts_left = max(0, 10 - inn2.total_wickets)
            result = f"{team_b} won by {wkts_left} wicket{'s' if wkts_left != 1 else ''}"
            derived_status = "completed"
            required_run_rate = 0.0
        elif inn2.completed:
            if inn2.total_runs == inn1.total_runs:
                result = "Match tied"
            else:
                margin = inn1.total_runs - inn2.total_runs
                result = f"{team_a} won by {margin} run{'s' if margin != 1 else ''}"
            derived_status = "completed"
            required_run_rate = None
        else:
            required_run_rate = round(runs_needed / (balls_remaining / 6.0), 2) if balls_remaining > 0 else 0.0

    # Active batters & bowler cards
    batting_card = [
        line.to_dict(
            on_strike=(name == active_inn.striker and not line.is_out),
            at_crease=(name in (active_inn.striker, active_inn.non_striker) and not line.is_out),
        )
        for name, line in active_inn.batters.items()
    ]
    striker_dict = next((b for b in batting_card if b["name"] == active_inn.striker), None)
    non_striker_dict = next((b for b in batting_card if b["name"] == active_inn.non_striker), None)

    bowling_card = [
        line.to_dict(is_current=(name == active_inn.current_bowler))
        for name, line in active_inn.bowler_stats.items()
    ]
    current_bowler_dict = next((b for b in bowling_card if b["name"] == active_inn.current_bowler), None)

    completed_overs = active_inn.legal_balls // 6
    current_over_number = completed_overs

    # Next over open for predictions (has not started any ball yet)
    next_predictable_over: Optional[int] = None
    if derived_status != "completed":
        candidate = completed_overs
        while candidate in active_inn.started_overs and candidate < overs_limit:
            candidate += 1
        if candidate < overs_limit:
            next_predictable_over = candidate

    # Last completed (or latest active) over summary
    last_over_summary: Optional[Dict[str, Any]] = None
    if active_inn.over_balls:
        target_over = max(active_inn.completed_overs_set) if active_inn.completed_overs_set else max(active_inn.over_balls.keys())
        ov_balls = active_inn.over_balls[target_over]
        last_over_summary = {
            "innings": active_inn.innings,
            "over": target_over,
            "runs": active_inn.over_runs.get(target_over, 0),
            "wickets": sum(1 for x in ov_balls if bool(_get(x, "wicket", False))),
            "fours": sum(1 for x in ov_balls if _get(x, "delivery_type", "legal") in ("legal", "no_ball") and int(_get(x, "runs", 0)) == 4),
            "sixes": sum(1 for x in ov_balls if _get(x, "delivery_type", "legal") in ("legal", "no_ball") and int(_get(x, "runs", 0)) == 6),
            "balls": [ball_to_dict(x) for x in ov_balls],
            "completed": target_over in active_inn.completed_overs_set,
        }

    # Combine innings summaries
    summaries = [inn1.summary_dict()]
    if inn1.completed or inn2_balls:
        summaries.append(inn2.summary_dict())

    # Combined stats across both innings for AI retrieval
    all_batters_combined: List[Dict[str, Any]] = []
    for inn in (inn1, inn2):
        for b_line in inn.batters.values():
            d = b_line.to_dict()
            d["team"] = inn.batting_team
            d["innings"] = inn.innings
            all_batters_combined.append(d)

    all_bowlers_combined: List[Dict[str, Any]] = []
    for inn in (inn1, inn2):
        for bw_line in inn.bowler_stats.values():
            d = bw_line.to_dict()
            d["team"] = inn.bowling_team
            d["innings"] = inn.innings
            all_bowlers_combined.append(d)

    recent_balls = [ball_to_dict(b) for b in ordered[-12:]][::-1]

    return {
        "id": match_id,
        "team_a": team_a,
        "team_b": team_b,
        "team_a_short": team_a_short,
        "team_b_short": team_b_short,
        "status": derived_status,
        "current_innings": current_innings,
        "current_cycle": current_cycle,
        "overs_limit": overs_limit,
        "venue": venue,
        "batting_team": active_inn.batting_team,
        "bowling_team": active_inn.bowling_team,
        "total_runs": active_inn.total_runs,
        "total_wickets": active_inn.total_wickets,
        "legal_balls": active_inn.legal_balls,
        "overs": format_overs(active_inn.legal_balls),
        "completed_overs": completed_overs,
        "current_over_number": current_over_number,
        "run_rate": calc_run_rate(active_inn.total_runs, active_inn.legal_balls),
        "target": target,
        "required_run_rate": required_run_rate,
        "balls_remaining": balls_remaining,
        "runs_needed": runs_needed,
        "result": result,
        "latest_seq": latest_seq,
        "extras_total": active_inn.extras_total,
        "extras_breakdown": dict(active_inn.extras_breakdown),
        "total_fours": active_inn.total_fours,
        "total_sixes": active_inn.total_sixes,
        "striker": striker_dict,
        "non_striker": non_striker_dict,
        "current_bowler": current_bowler_dict,
        "batting_card": batting_card,
        "bowling_card": bowling_card,
        "innings_summaries": summaries,
        "recent_balls": recent_balls,
        "next_predictable_over": next_predictable_over,
        "last_over_summary": last_over_summary,
        # Extra internal grounding fields (omitted by Pydantic MatchDetailResponse automatically)
        "_active_started_overs": sorted(active_inn.started_overs),
        "_active_completed_overs": sorted(active_inn.completed_overs_set),
        "_inn1_started_overs": sorted(inn1.started_overs),
        "_inn2_started_overs": sorted(inn2.started_overs),
        "_inn1_completed": inn1.completed,
        "_inn2_completed": inn2.completed,
        "_inn1_over_runs": dict(inn1.over_runs),
        "_inn2_over_runs": dict(inn2.over_runs),
        "_all_batters": all_batters_combined,
        "_all_bowlers": all_bowlers_combined,
    }


def generate_next_delivery(
    state: Dict[str, Any],
    rng: random.Random,
    override_delivery_type: Optional[str] = None,
    override_runs: Optional[int] = None,
    override_wicket: Optional[bool] = None,
) -> Dict[str, Any]:
    """Generate the next realistic delivery based on current match state.

    Respects legal vs illegal delivery ball numbering:
    - Legal delivery (legal, bye, leg_bye) increments legal ball count (1..6 within over).
    - Wide/no-ball keeps the current ball_number (doesn't advance the over).
    """
    innings = int(state["current_innings"])
    legal_balls = int(state["legal_balls"])
    over_number = legal_balls // 6
    current_ball_in_over = legal_balls % 6  # 0..5 before this delivery

    striker = state["striker"]["name"] if state.get("striker") else "Batter 1"
    non_striker = state["non_striker"]["name"] if state.get("non_striker") else "Batter 2"
    bowler = state["current_bowler"]["name"] if state.get("current_bowler") else "Bowler 1"

    delivery_type = override_delivery_type
    runs = override_runs
    extras = 0
    wicket = bool(override_wicket) if override_wicket is not None else False
    wicket_type: Optional[str] = None
    batsman_out: Optional[str] = None

    if delivery_type is None:
        roll = rng.random()
        if roll < 0.045:
            delivery_type = "wide"
        elif roll < 0.065:
            delivery_type = "no_ball"
        elif roll < 0.085:
            delivery_type = "bye"
        elif roll < 0.110:
            delivery_type = "leg_bye"
        else:
            delivery_type = "legal"

    if delivery_type == "wide":
        extras = 1 if override_runs is None else max(1, override_runs)
        runs = 0
        wicket = False
    elif delivery_type == "no_ball":
        extras = 1
        if runs is None:
            runs = rng.choices([0, 1, 2, 4, 6], weights=[35, 30, 10, 15, 10])[0]
        wicket = False
    elif delivery_type in ("bye", "leg_bye"):
        extras = runs if (runs is not None and runs > 0) else rng.choices([1, 2, 4], weights=[72, 18, 10])[0]
        runs = 0
        wicket = False
    else:
        delivery_type = "legal"
        if override_wicket is True:
            wicket = True
            runs = 0
        elif runs is not None:
            wicket = bool(override_wicket) if override_wicket is not None else False
        else:
            # Realistic T20 outcome distribution
            outcome = rng.choices(
                ["dot", "1", "2", "3", "4", "6", "W"],
                weights=[28, 36, 10, 2, 13, 6, 5],
            )[0]
            if outcome == "W":
                wicket = True
                runs = 0
            elif outcome == "dot":
                runs = 0
            else:
                runs = int(outcome)

    if wicket:
        wicket_type = rng.choice(WICKET_TYPES)
        batsman_out = striker
        runs = 0

    is_legal = delivery_type in LEGAL_TYPES
    ball_number = (current_ball_in_over + 1) if is_legal else max(1, current_ball_in_over)
    total_runs = int(runs) + int(extras)

    return {
        "innings": innings,
        "over_number": over_number,
        "ball_number": ball_number,
        "runs": int(runs),
        "extras": int(extras),
        "total_runs": total_runs,
        "wicket": wicket,
        "delivery_type": delivery_type,
        "striker": striker,
        "non_striker": non_striker,
        "bowler": bowler,
        "batsman_out": batsman_out,
        "wicket_type": wicket_type,
        "is_legal": is_legal,
        "completed_over": is_legal and ((legal_balls + 1) % 6 == 0),
    }
