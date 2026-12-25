"""Demo provider wrapper preserving the existing local ball simulator unchanged."""
from __future__ import annotations

from typing import Any, Dict, List

from app.config import settings
from app.services.providers.base import (
    CricketDataProvider,
    NormalizedMatchSnapshot,
    NormalizedMatchSummary,
)


class DemoCricketProvider(CricketDataProvider):
    """Represents the built-in continuous cricket simulator for match_id='demo'."""

    name = "demo"
    supports_ball_by_ball = True

    def is_configured(self) -> bool:
        return True

    async def list_matches(self) -> List[NormalizedMatchSummary]:
        return [
            NormalizedMatchSummary(
                provider="demo",
                external_match_id=settings.demo_match_id,
                name="Mumbai Mavericks vs Bengaluru Blazers (Demo)",
                team_a="Mumbai Mavericks",
                team_b="Bengaluru Blazers",
                team_a_short="MUM",
                team_b_short="BLR",
                match_format="t20",
                overs_limit=settings.demo_overs_limit,
                status="live",
                venue="Krikbuzz Arena, Mumbai",
                status_note="Simulated live demo match",
                is_delayed=False,
            )
        ]

    async def fetch_match_snapshot(self, external_match_id: str) -> NormalizedMatchSnapshot:
        raise NotImplementedError(
            "Demo matches are driven directly by BallSimulator; do not poll them via external sync."
        )

    def get_quota_status(self) -> Dict[str, Any]:
        return {
            "provider": self.name,
            "configured": True,
            "simulator_enabled": settings.simulator_enabled,
            "interval_seconds": settings.simulator_interval_seconds,
            "quota_note": "Unlimited local simulator (demo data).",
        }
