"""Cricket data provider adapters package."""
from app.services.providers.base import (
    CricketDataProvider,
    NormalizedDelivery,
    NormalizedMatchSnapshot,
    NormalizedMatchSummary,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderSchemaError,
    ProviderUnavailableError,
)
from app.services.providers.cricketdata_provider import CricketDataProviderAdapter
from app.services.providers.demo_provider import DemoCricketProvider
from app.services.providers.registry import provider_registry

__all__ = [
    "CricketDataProvider",
    "CricketDataProviderAdapter",
    "DemoCricketProvider",
    "NormalizedDelivery",
    "NormalizedMatchSnapshot",
    "NormalizedMatchSummary",
    "ProviderAuthError",
    "ProviderError",
    "ProviderRateLimitError",
    "ProviderSchemaError",
    "ProviderUnavailableError",
    "provider_registry",
]
