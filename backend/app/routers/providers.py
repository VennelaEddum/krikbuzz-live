"""External cricket data provider status and admin tracking routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models.match import Match
from app.models.user import User
from app.services.match_state_helper import get_match_provenance
from app.services.providers.base import (
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from app.services.providers.registry import provider_registry
from app.services.real_match_sync import real_match_sync, upsert_tracked_match
from app.utils.dependencies import get_db, require_admin

router = APIRouter(prefix="/api/providers", tags=["Providers"])


def _require_configured_external_provider():
    ext = provider_registry.get_external_provider()
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "No external cricket data provider is active. "
                "Set CRICKET_DATA_PROVIDER=cricketdata (or hybrid) and CRICKET_API_KEY in backend .env."
            ),
        )
    if not ext.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="External provider API key (CRICKET_API_KEY) is not configured on the backend.",
        )
    return ext


@router.get("/status")
def get_providers_status() -> dict:
    """Public non-sensitive status of demo & external cricket data providers."""
    return {
        **provider_registry.get_status(),
        "sync_worker": real_match_sync.get_worker_status(),
    }


@router.get("/matches")
async def discover_provider_matches(_admin: User = Depends(require_admin)) -> dict:
    """List live, upcoming, and recent matches from the configured external provider (admin only)."""
    ext = _require_configured_external_provider()
    try:
        summaries = await ext.list_matches()
    except ProviderAuthError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except ProviderRateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except (ProviderUnavailableError, ProviderError) as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    return {
        "provider": ext.name,
        "count": len(summaries),
        "is_delayed_tier": settings.cricket_provider_delayed,
        "matches": [
            {
                "provider": s.provider,
                "external_match_id": s.external_match_id,
                "name": s.name,
                "team_a": s.team_a,
                "team_b": s.team_b,
                "team_a_short": s.team_a_short,
                "team_b_short": s.team_b_short,
                "match_format": s.match_format,
                "overs_limit": s.overs_limit,
                "status": s.status,
                "venue": s.venue,
                "status_note": s.status_note,
                "scheduled_start": s.scheduled_start.isoformat() if s.scheduled_start else None,
                "innings_summaries": s.innings_summaries,
                "is_delayed": s.is_delayed,
            }
            for s in summaries
        ],
    }


@router.post("/matches/{external_match_id}/track", status_code=201)
async def track_provider_match(
    external_match_id: str,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    """Import an external match for live synchronization and run its initial sync (admin only)."""
    ext = _require_configured_external_provider()
    try:
        snapshot = await ext.fetch_match_snapshot(external_match_id)
    except ProviderAuthError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except ProviderRateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except (ProviderUnavailableError, ProviderError) as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    match = upsert_tracked_match(db, snapshot.summary, delay_note=snapshot.delay_note)
    sync_result = await real_match_sync.sync_match(match.id, provider=ext)
    db.refresh(match)
    return {
        "match_id": match.id,
        **get_match_provenance(match),
        "sync": sync_result,
    }


@router.post("/matches/{match_id}/sync")
async def trigger_match_sync(
    match_id: str,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    """Trigger an immediate sync for a tracked external match (admin only)."""
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Match '{match_id}' not found.")
    if (match.provider or "demo") == "demo":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Demo match is driven by the local simulator and cannot be synced from an external provider.",
        )
    ext = _require_configured_external_provider()
    result = await real_match_sync.sync_match(match.id, provider=ext)
    if result.get("status") == "rate_limited":
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="External provider rate limit reached.")
    if result.get("status") == "auth_error":
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=result.get("error") or "Provider auth error.")
    return result
