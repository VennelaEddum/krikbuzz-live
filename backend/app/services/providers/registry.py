"""Provider registry selecting cricket data adapters from environment configuration."""
from __future__ import annotations

import logging
from typing import Optional

from app.config import settings
from app.services.providers.base import CricketDataProvider
from app.services.providers.cricketdata_provider import CricketDataProviderAdapter
from app.services.providers.demo_provider import DemoCricketProvider

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """Central registry making future adapters (e.g., Sportmonks) a one-line addition."""

    def __init__(self) -> None:
        self._demo = DemoCricketProvider()
        self._external_override: Optional[CricketDataProvider] = None
        self._external_instance: Optional[CricketDataProvider] = None

    def set_external_provider_for_testing(self, provider: Optional[CricketDataProvider]) -> None:
        self._external_override = provider

    def get_mode(self) -> str:
        mode = (settings.cricket_data_provider or "demo").strip().lower()
        if mode not in ("demo", "cricketdata", "sportmonks", "hybrid"):
            logger.warning("Unknown CRICKET_DATA_PROVIDER='%s'; falling back to 'demo'.", mode)
            return "demo"
        return mode

    def get_demo_provider(self) -> DemoCricketProvider:
        return self._demo

    def get_external_provider(self) -> Optional[CricketDataProvider]:
        if self._external_override is not None:
            return self._external_override

        mode = self.get_mode()
        if mode == "demo":
            return None
        if mode == "sportmonks":
            # Extensibility slot: implement SportmonksProviderAdapter without rewriting sync/routers
            logger.info("Sportmonks provider adapter not yet configured; external sync inactive.")
            return None

        # Default external adapter for "cricketdata" and "hybrid"
        if self._external_instance is None or self._external_instance.name != "cricketdata":
            self._external_instance = CricketDataProviderAdapter(
                api_key=settings.cricket_api_key,
                base_url=settings.cricket_api_base_url,
                is_delayed_tier=settings.cricket_provider_delayed,
                try_ball_by_ball=False,  # Opt-in once on a plan that supports match_bbb
            )
        return self._external_instance

    def reset(self) -> None:
        self._external_override = None
        self._external_instance = None

    def get_status(self) -> dict:
        mode = self.get_mode()
        ext = self.get_external_provider()
        if ext is None:
            return {
                "mode": mode,
                "active_external_provider": None,
                "external_configured": False,
                "demo_enabled": settings.simulator_enabled,
                "quota": self._demo.get_quota_status(),
            }
        return {
            "mode": mode,
            "active_external_provider": ext.name,
            "external_configured": ext.is_configured(),
            "demo_enabled": settings.simulator_enabled,
            "quota": ext.get_quota_status(),
        }


provider_registry = ProviderRegistry()
