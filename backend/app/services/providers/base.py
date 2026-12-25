"""Extensible cricket data provider abstraction layer."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


def sanitize_secret(text: str, secret: Optional[str]) -> str:
    """Redact API keys from any error string or log message."""
    cleaned = str(text or "")
    if secret and len(secret) >= 4:
        cleaned = cleaned.replace(secret, "***REDACTED***")
    return cleaned


class ProviderError(Exception):
    """Base exception for external cricket provider failures."""


class ProviderAuthError(ProviderError):
    """Raised when provider API key is missing, invalid, or blocked."""


class ProviderRateLimitError(ProviderError):
    """Raised when provider rate limit or daily quota is exceeded."""

    def __init__(self, message: str, retry_after_seconds: Optional[int] = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class ProviderUnavailableError(ProviderError):
    """Raised on network timeouts, HTTP 5xx, or unreachable upstream provider."""


class ProviderSchemaError(ProviderError):
    """Raised when upstream payload cannot be parsed safely."""


@dataclass
class NormalizedDelivery:
    """A genuine delivery event supplied by an external provider (never fabricated)."""

    external_event_key: str
    innings: int
    over_number: int
    ball_number: int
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
    commentary: str = ""
    timestamp: Optional[datetime] = None


@dataclass
class NormalizedMatchSummary:
    """Provider-agnostic match summary for discovery and listing."""

    provider: str
    external_match_id: str
    name: str
    team_a: str
    team_b: str
    team_a_short: str
    team_b_short: str
    match_format: str = "t20"
    overs_limit: int = 20
    status: str = "upcoming"  # live | upcoming | completed
    venue: str = "Unknown Venue"
    scheduled_start: Optional[datetime] = None
    status_note: str = ""
    innings_summaries: List[Dict[str, Any]] = field(default_factory=list)
    is_delayed: bool = False


@dataclass
class NormalizedMatchSnapshot:
    """Authoritative point-in-time snapshot of a real cricket match."""

    summary: NormalizedMatchSummary
    current_innings: int = 1
    batting_team: str = ""
    bowling_team: str = ""
    total_runs: int = 0
    total_wickets: int = 0
    legal_balls: int = 0
    overs: str = "0.0"
    completed_overs: int = 0
    current_over_number: int = 0
    run_rate: float = 0.0
    target: Optional[int] = None
    required_run_rate: Optional[float] = None
    balls_remaining: Optional[int] = None
    runs_needed: Optional[int] = None
    result: Optional[str] = None
    extras_total: int = 0
    extras_breakdown: Dict[str, int] = field(
        default_factory=lambda: {"wides": 0, "no_balls": 0, "byes": 0, "leg_byes": 0}
    )
    total_fours: int = 0
    total_sixes: int = 0
    striker: Optional[Dict[str, Any]] = None
    non_striker: Optional[Dict[str, Any]] = None
    current_bowler: Optional[Dict[str, Any]] = None
    batting_card: List[Dict[str, Any]] = field(default_factory=list)
    bowling_card: List[Dict[str, Any]] = field(default_factory=list)
    innings_summaries: List[Dict[str, Any]] = field(default_factory=list)
    deliveries: List[NormalizedDelivery] = field(default_factory=list)
    has_ball_by_ball: bool = False
    is_delayed: bool = False
    delay_note: Optional[str] = None
    quota_info: Dict[str, Any] = field(default_factory=dict)


class CricketDataProvider(ABC):
    """Abstract interface implemented by Demo, CricketData.org, and future Sportmonks adapters."""

    name: str = "base"
    supports_ball_by_ball: bool = False

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if this provider has required credentials/config to operate."""

    @abstractmethod
    async def list_matches(self) -> List[NormalizedMatchSummary]:
        """Return live, upcoming, and recent matches available from the provider."""

    @abstractmethod
    async def fetch_match_snapshot(self, external_match_id: str) -> NormalizedMatchSnapshot:
        """Fetch authoritative latest match state and any genuinely available deliveries."""

    def get_quota_status(self) -> Dict[str, Any]:
        """Return non-sensitive rate-limit / quota telemetry."""
        return {"provider": self.name, "configured": self.is_configured()}
