"""Match and ball schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field


class BallOut(BaseModel):
    type: str = "ball"
    seq: int
    match_id: str
    innings: int
    over: int
    ball: int
    runs: int
    extras: int
    total_runs: int
    wicket: bool
    delivery_type: str = "legal"
    striker: str = ""
    non_striker: str = ""
    bowler: str = ""
    batsman_out: Optional[str] = None
    wicket_type: Optional[str] = None
    timestamp: str
    commentary: str = ""


class BallsResponse(BaseModel):
    balls: List[BallOut]


class SimulateRequest(BaseModel):
    count: int = Field(default=1, ge=1, le=50)
    seed: Optional[int] = None
    delivery_type: Optional[str] = None
    runs: Optional[int] = Field(default=None, ge=0, le=6)
    wicket: Optional[bool] = None
    reset_cycle: bool = False


class MatchSummary(BaseModel):
    id: str
    team_a: str
    team_b: str
    team_a_short: str
    team_b_short: str
    status: str
    current_innings: int
    current_cycle: int
    overs_limit: int
    venue: str
    total_runs: int
    total_wickets: int
    overs: str
    run_rate: float
    target: Optional[int] = None
    required_run_rate: Optional[float] = None
    latest_seq: int
    batting_team: str
    bowling_team: str
    provider: str = "demo"
    external_match_id: Optional[str] = None
    match_format: str = "t20"
    data_source: str = "demo_simulator"
    source_label: str = "DEMO SIMULATOR"
    is_demo_data: bool = True
    has_ball_by_ball: bool = True
    sync_status: str = "demo"
    last_synced_at: Optional[str] = None
    data_delay_note: Optional[str] = None
    scheduled_start: Optional[str] = None
    created_at: Optional[datetime] = None


class MatchDetailResponse(BaseModel):
    id: str
    team_a: str
    team_b: str
    team_a_short: str
    team_b_short: str
    status: str
    current_innings: int
    current_cycle: int
    overs_limit: int
    venue: str
    batting_team: str
    bowling_team: str
    total_runs: int
    total_wickets: int
    legal_balls: int
    overs: str
    completed_overs: int
    current_over_number: int
    run_rate: float
    target: Optional[int] = None
    required_run_rate: Optional[float] = None
    balls_remaining: Optional[int] = None
    runs_needed: Optional[int] = None
    result: Optional[str] = None
    latest_seq: int
    extras_total: int
    extras_breakdown: dict[str, int]
    total_fours: int
    total_sixes: int
    striker: Optional[dict[str, Any]] = None
    non_striker: Optional[dict[str, Any]] = None
    current_bowler: Optional[dict[str, Any]] = None
    batting_card: List[dict[str, Any]]
    bowling_card: List[dict[str, Any]]
    innings_summaries: List[dict[str, Any]]
    recent_balls: List[BallOut]
    next_predictable_over: Optional[int] = None
    last_over_summary: Optional[dict[str, Any]] = None
    provider: str = "demo"
    external_match_id: Optional[str] = None
    match_format: str = "t20"
    data_source: str = "demo_simulator"
    source_label: str = "DEMO SIMULATOR"
    is_demo_data: bool = True
    has_ball_by_ball: bool = True
    sync_status: str = "demo"
    last_synced_at: Optional[str] = None
    data_delay_note: Optional[str] = None
    scheduled_start: Optional[str] = None
