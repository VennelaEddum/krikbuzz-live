"""Background synchronization worker for real external cricket matches.

Reuses the existing Match/Ball tables and WebSocketManager so real match updates
flow through the exact same real-time pipeline as the demo simulator — while
never fabricating deliveries, scores, or commentary.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.ball import Ball
from app.models.match import Match
from app.services.analytics_service import sync_player_statistics
from app.services.cricket_engine import ball_to_dict
from app.services.fantasy_service import award_fantasy_points_for_ball
from app.services.match_state_helper import build_match_state, get_match_provenance
from app.services.notification_service import generate_notifications_for_ball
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
    sanitize_secret,
)
from app.services.providers.registry import provider_registry
from app.services.websocket_manager import ws_manager
from app.services.win_probability import calculate_win_probability

logger = logging.getLogger(__name__)


def make_internal_match_id(provider: str, external_match_id: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", external_match_id.strip().lower()).strip("-")
    prefix = re.sub(r"[^a-z0-9]+", "", provider.strip().lower()) or "ext"
    candidate = f"{prefix}-{slug}"
    return candidate[:64]


def upsert_tracked_match(
    db: Session,
    summary: NormalizedMatchSummary,
    delay_note: Optional[str] = None,
) -> Match:
    """Create or update a tracked external Match row without disturbing existing history."""
    match_id = make_internal_match_id(summary.provider, summary.external_match_id)
    match = (
        db.query(Match)
        .filter(Match.provider == summary.provider, Match.external_match_id == summary.external_match_id)
        .first()
    )
    if match is None:
        match = db.query(Match).filter(Match.id == match_id).first()

    if match is None:
        match = Match(
            id=match_id,
            team_a=summary.team_a[:100],
            team_b=summary.team_b[:100],
            team_a_short=summary.team_a_short[:8],
            team_b_short=summary.team_b_short[:8],
            status=summary.status,
            current_innings=1,
            current_cycle=1,
            overs_limit=max(1, int(summary.overs_limit or 20)),
            venue=summary.venue[:150],
            provider=summary.provider,
            external_match_id=summary.external_match_id,
            match_format=summary.match_format[:16],
            scheduled_start=summary.scheduled_start,
            sync_status="delayed" if summary.is_delayed else "idle",
            has_ball_by_ball=False,
            data_delay_note=delay_note,
        )
        db.add(match)
        try:
            db.commit()
            db.refresh(match)
        except IntegrityError:
            db.rollback()
            match = db.query(Match).filter(Match.id == match_id).first()
            assert match is not None
    else:
        match.team_a = summary.team_a[:100]
        match.team_b = summary.team_b[:100]
        match.team_a_short = summary.team_a_short[:8]
        match.team_b_short = summary.team_b_short[:8]
        match.venue = summary.venue[:150]
        match.match_format = summary.match_format[:16]
        if summary.scheduled_start is not None:
            match.scheduled_start = summary.scheduled_start
        if delay_note is not None:
            match.data_delay_note = delay_note
        db.commit()
        db.refresh(match)
    return match


def _snapshot_to_json_dict(snap: NormalizedMatchSnapshot) -> Dict[str, Any]:
    return {
        "status": snap.summary.status,
        "current_innings": snap.current_innings,
        "batting_team": snap.batting_team,
        "bowling_team": snap.bowling_team,
        "total_runs": snap.total_runs,
        "total_wickets": snap.total_wickets,
        "legal_balls": snap.legal_balls,
        "overs": snap.overs,
        "completed_overs": snap.completed_overs,
        "current_over_number": snap.current_over_number,
        "run_rate": snap.run_rate,
        "target": snap.target,
        "required_run_rate": snap.required_run_rate,
        "balls_remaining": snap.balls_remaining,
        "runs_needed": snap.runs_needed,
        "result": snap.result,
        "extras_total": snap.extras_total,
        "extras_breakdown": snap.extras_breakdown,
        "total_fours": snap.total_fours,
        "total_sixes": snap.total_sixes,
        "striker": snap.striker,
        "non_striker": snap.non_striker,
        "current_bowler": snap.current_bowler,
        "batting_card": snap.batting_card,
        "bowling_card": snap.bowling_card,
        "innings_summaries": snap.innings_summaries,
        "status_note": snap.summary.status_note,
    }


def _scoreboard_signature(snap_dict: Dict[str, Any]) -> tuple:
    return (
        snap_dict.get("status"),
        snap_dict.get("current_innings"),
        snap_dict.get("total_runs"),
        snap_dict.get("total_wickets"),
        snap_dict.get("overs"),
        snap_dict.get("result"),
        len(snap_dict.get("batting_card") or []),
        len(snap_dict.get("bowling_card") or []),
    )


class RealMatchSyncWorker:
    """Quota-aware background sync worker reusing WebSocketManager."""

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self._backoff_until: Optional[datetime] = None
        self._sync_locks: Dict[str, asyncio.Lock] = {}
        self._last_worker_error: Optional[str] = None
        self._last_tick_at: Optional[datetime] = None

    def _get_lock(self, match_id: str) -> asyncio.Lock:
        lock = self._sync_locks.get(match_id)
        if lock is None:
            lock = asyncio.Lock()
            self._sync_locks[match_id] = lock
        return lock

    def get_worker_status(self) -> Dict[str, Any]:
        return {
            "enabled": settings.cricket_sync_enabled,
            "running": bool(self._task and not self._task.done()),
            "interval_seconds": max(15.0, float(settings.cricket_sync_interval_seconds)),
            "max_matches_per_tick": max(1, int(settings.cricket_sync_max_matches)),
            "backoff_until": self._backoff_until.isoformat() if self._backoff_until else None,
            "last_tick_at": self._last_tick_at.isoformat() if self._last_tick_at else None,
            "last_error": self._last_worker_error,
        }

    def _try_acquire_postgres_leader_lock(self, db: Session) -> bool:
        if db.bind is None or db.bind.dialect.name != "postgresql":
            return True
        return bool(db.execute(text("SELECT pg_try_advisory_lock(8842102)")).scalar())

    def _release_postgres_leader_lock(self, db: Session) -> None:
        if db.bind is None or db.bind.dialect.name != "postgresql":
            return
        try:
            db.execute(text("SELECT pg_advisory_unlock(8842102)"))
        except Exception:
            pass

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        ext = provider_registry.get_external_provider()
        if not settings.cricket_sync_enabled or ext is None or not ext.is_configured():
            logger.info(
                "Real match sync worker inactive (provider=%s, configured=%s).",
                provider_registry.get_mode(),
                bool(ext and ext.is_configured()),
            )
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._run_loop())
        logger.info(
            "Real match sync worker started for provider='%s' (interval=%.1fs)",
            ext.name,
            max(15.0, float(settings.cricket_sync_interval_seconds)),
        )

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run_loop(self) -> None:
        interval = max(15.0, float(settings.cricket_sync_interval_seconds))
        while not self._stop_event.is_set():
            try:
                await self.sync_all_tracked_live_matches()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self._last_worker_error = sanitize_secret(str(exc), settings.cricket_api_key)[:200]
                logger.warning("Real match sync loop error: %s", self._last_worker_error)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass

    async def sync_all_tracked_live_matches(self) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        self._last_tick_at = now
        if self._backoff_until and now < self._backoff_until:
            return {"synced": 0, "skipped_backoff": True, "backoff_until": self._backoff_until.isoformat()}

        ext = provider_registry.get_external_provider()
        if ext is None or not ext.is_configured():
            return {"synced": 0, "reason": "provider_not_configured"}

        def _list_targets() -> List[str]:
            with SessionLocal() as db:
                if not settings.is_sqlite and not self._try_acquire_postgres_leader_lock(db):
                    return []
                try:
                    rows = (
                        db.query(Match.id)
                        .filter(
                            Match.provider == ext.name,
                            Match.external_match_id.isnot(None),
                            Match.status.in_(("live", "upcoming")),
                        )
                        .order_by(Match.last_synced_at.asc().nullsfirst())
                        .limit(max(1, int(settings.cricket_sync_max_matches)))
                        .all()
                    )
                    return [r[0] for r in rows]
                finally:
                    if not settings.is_sqlite:
                        self._release_postgres_leader_lock(db)

        targets = await asyncio.to_thread(_list_targets)
        results = []
        for mid in targets:
            res = await self.sync_match(mid, provider=ext)
            results.append(res)
            if res.get("status") in ("rate_limited", "auth_error"):
                break
        return {"synced": len(results), "results": results}

    async def sync_match(
        self,
        match_id: str,
        provider: Optional[CricketDataProvider] = None,
    ) -> Dict[str, Any]:
        """Synchronize a single tracked external match and broadcast via existing WebSocketManager."""
        lock = self._get_lock(match_id)
        async with lock:
            def _load_match():
                with SessionLocal() as db:
                    m = db.query(Match).filter(Match.id == match_id).first()
                    if m is None:
                        return None
                    return m.id, m.provider, m.external_match_id

            info = await asyncio.to_thread(_load_match)
            if info is None:
                return {"match_id": match_id, "status": "not_found"}
            mid, prov_name, ext_id = info
            if prov_name == "demo" or not ext_id:
                return {"match_id": mid, "status": "skipped_demo"}

            ext = provider or provider_registry.get_external_provider()
            if ext is None or not ext.is_configured():
                return {"match_id": mid, "status": "provider_not_configured"}

            try:
                snapshot = await ext.fetch_match_snapshot(ext_id)
            except ProviderRateLimitError as exc:
                retry_sec = max(30, int(exc.retry_after_seconds or 300))
                self._backoff_until = datetime.now(timezone.utc) + timedelta(seconds=retry_sec)
                self._last_worker_error = sanitize_secret(str(exc), settings.cricket_api_key)[:200]
                await asyncio.to_thread(self._mark_sync_status, mid, "rate_limited", self._last_worker_error)
                await ws_manager.broadcast_event(
                    mid,
                    {
                        "type": "match_update",
                        "match_id": mid,
                        "sync_status": "rate_limited",
                        "data_delay_note": "Provider rate limit reached; showing last synced score.",
                    },
                )
                return {"match_id": mid, "status": "rate_limited", "retry_after_seconds": retry_sec}
            except ProviderAuthError as exc:
                self._last_worker_error = sanitize_secret(str(exc), settings.cricket_api_key)[:200]
                await asyncio.to_thread(self._mark_sync_status, mid, "error", self._last_worker_error)
                return {"match_id": mid, "status": "auth_error", "error": self._last_worker_error}
            except (ProviderUnavailableError, ProviderSchemaError, ProviderError) as exc:
                self._last_worker_error = sanitize_secret(str(exc), settings.cricket_api_key)[:200]
                await asyncio.to_thread(self._mark_sync_status, mid, "stale", self._last_worker_error)
                await ws_manager.broadcast_event(
                    mid,
                    {
                        "type": "match_update",
                        "match_id": mid,
                        "sync_status": "stale",
                        "data_delay_note": "Provider temporarily unavailable; preserving last synced score.",
                    },
                )
                return {"match_id": mid, "status": "error", "error": self._last_worker_error}

            applied = await asyncio.to_thread(self._apply_snapshot_sync, mid, snapshot)
            new_balls = applied["new_balls"]
            v2_events = applied["v2_events"]
            score_changed = applied["score_changed"]
            state = applied["state"]

            # Broadcast genuine new deliveries via existing WebSocket ball channel (strict seq order)
            for b_payload in new_balls:
                await ws_manager.broadcast_ball(mid, b_payload)

            for evt in v2_events:
                await ws_manager.broadcast_event(mid, evt)

            if score_changed or not new_balls:
                # Emit non-breaking match_update for scorecard-only syncs & freshness metadata
                await ws_manager.broadcast_event(
                    mid,
                    {
                        "type": "match_update",
                        "match_id": mid,
                        "provider": state["provider"],
                        "data_source": state["data_source"],
                        "source_label": state["source_label"],
                        "is_demo_data": False,
                        "has_ball_by_ball": state["has_ball_by_ball"],
                        "sync_status": state["sync_status"],
                        "last_synced_at": state["last_synced_at"],
                        "data_delay_note": state["data_delay_note"],
                        "scoreboard": {
                            "current_innings": state["current_innings"],
                            "batting_team": state["batting_team"],
                            "bowling_team": state["bowling_team"],
                            "total_runs": state["total_runs"],
                            "total_wickets": state["total_wickets"],
                            "overs": state["overs"],
                            "run_rate": state["run_rate"],
                            "target": state["target"],
                            "required_run_rate": state["required_run_rate"],
                            "balls_remaining": state["balls_remaining"],
                            "runs_needed": state["runs_needed"],
                            "status": state["status"],
                            "result": state["result"],
                            "extras_total": state["extras_total"],
                            "extras_breakdown": state["extras_breakdown"],
                            "total_fours": state["total_fours"],
                            "total_sixes": state["total_sixes"],
                            "striker": state["striker"],
                            "non_striker": state["non_striker"],
                            "current_bowler": state["current_bowler"],
                            "batting_card": state["batting_card"],
                            "bowling_card": state["bowling_card"],
                            "innings_summaries": state["innings_summaries"],
                            "latest_seq": state["latest_seq"],
                        },
                    },
                )
                if score_changed:
                    wp = calculate_win_probability(state)
                    await ws_manager.broadcast_event(
                        mid,
                        {
                            "type": "win_probability_update",
                            "match_id": mid,
                            "seq": state["latest_seq"],
                            "innings": state["current_innings"],
                            "overs": state["overs"],
                            **wp,
                        },
                    )
                    await ws_manager.broadcast_event(
                        mid,
                        {
                            "type": "analytics_update",
                            "match_id": mid,
                            "seq": state["latest_seq"],
                            "run_rate": state["run_rate"],
                            "required_run_rate": state["required_run_rate"],
                            "total_runs": state["total_runs"],
                            "total_wickets": state["total_wickets"],
                            "overs": state["overs"],
                        },
                    )

            self._last_worker_error = None
            return {
                "match_id": mid,
                "status": "ok",
                "new_deliveries": len(new_balls),
                "score_changed": score_changed,
                "has_ball_by_ball": state["has_ball_by_ball"],
                "sync_status": state["sync_status"],
                "latest_seq": state["latest_seq"],
            }

    def _mark_sync_status(self, match_id: str, sync_status: str, note: Optional[str]) -> None:
        with SessionLocal() as db:
            m = db.query(Match).filter(Match.id == match_id).first()
            if m is None:
                return
            m.sync_status = sync_status
            if note:
                m.data_delay_note = note[:240]
            db.commit()

    def _apply_snapshot_sync(self, match_id: str, snap: NormalizedMatchSnapshot) -> Dict[str, Any]:
        with SessionLocal() as db:
            match = db.query(Match).filter(Match.id == match_id).first()
            if match is None:
                raise ValueError(f"Match '{match_id}' not found.")

            prev_state = build_match_state(db, match)
            prev_sig = None
            if match.external_snapshot_json:
                try:
                    prev_sig = _scoreboard_signature(json.loads(match.external_snapshot_json))
                except ValueError:
                    prev_sig = None

            snap_dict = _snapshot_to_json_dict(snap)
            new_sig = _scoreboard_signature(snap_dict)
            score_changed = prev_sig != new_sig

            now = datetime.now(timezone.utc)
            match.team_a = snap.summary.team_a[:100]
            match.team_b = snap.summary.team_b[:100]
            match.team_a_short = snap.summary.team_a_short[:8]
            match.team_b_short = snap.summary.team_b_short[:8]
            match.status = snap.summary.status
            match.current_innings = snap.current_innings
            match.overs_limit = max(1, int(snap.summary.overs_limit or match.overs_limit))
            match.venue = snap.summary.venue[:150]
            match.match_format = snap.summary.match_format[:16]
            match.last_synced_at = now
            match.sync_status = "delayed" if snap.is_delayed else snap.summary.status
            match.has_ball_by_ball = bool(snap.has_ball_by_ball)
            match.data_delay_note = snap.delay_note
            match.external_snapshot_json = json.dumps(snap_dict)
            db.commit()
            db.refresh(match)

            # Persist only genuine provider deliveries, strictly deduplicated by external_event_key
            new_ball_rows: List[Ball] = []
            if snap.deliveries:
                existing_keys = {
                    row[0]
                    for row in db.query(Ball.external_event_key)
                    .filter(Ball.match_id == match.id, Ball.external_event_key.isnot(None))
                    .all()
                }
                max_seq = int(db.query(func.max(Ball.seq)).filter(Ball.match_id == match.id).scalar() or 0)
                ordered_deliveries: List[NormalizedDelivery] = sorted(
                    snap.deliveries,
                    key=lambda d: (d.innings, d.over_number, d.ball_number, d.external_event_key),
                )
                for d in ordered_deliveries:
                    if d.external_event_key in existing_keys:
                        continue
                    max_seq += 1
                    row = Ball(
                        match_id=match.id,
                        cycle=match.current_cycle,
                        seq=max_seq,
                        innings=d.innings,
                        over_number=d.over_number,
                        ball_number=d.ball_number,
                        runs=d.runs,
                        extras=d.extras,
                        total_runs=d.total_runs,
                        wicket=d.wicket,
                        delivery_type=d.delivery_type,
                        striker=d.striker,
                        non_striker=d.non_striker,
                        bowler=d.bowler,
                        batsman_out=d.batsman_out,
                        wicket_type=d.wicket_type,
                        commentary=d.commentary,
                        external_event_key=d.external_event_key,
                        timestamp=d.timestamp or now,
                    )
                    db.add(row)
                    try:
                        db.commit()
                        db.refresh(row)
                        existing_keys.add(d.external_event_key)
                        new_ball_rows.append(row)
                    except IntegrityError:
                        # Duplicate event caught at DB unique constraint level
                        db.rollback()
                        max_seq -= 1

            all_balls = (
                db.query(Ball)
                .filter(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
                .order_by(Ball.seq.asc())
                .all()
            )
            new_state = build_match_state(db, match, balls=all_balls)

            v2_events: List[Dict[str, Any]] = []
            new_ball_payloads: List[Dict[str, Any]] = []
            for row in new_ball_rows:
                payload = ball_to_dict(row)
                payload["cycle"] = match.current_cycle
                payload["provider"] = match.provider
                payload["scoreboard"] = {
                    "current_innings": new_state["current_innings"],
                    "batting_team": new_state["batting_team"],
                    "bowling_team": new_state["bowling_team"],
                    "total_runs": new_state["total_runs"],
                    "total_wickets": new_state["total_wickets"],
                    "overs": new_state["overs"],
                    "run_rate": new_state["run_rate"],
                    "target": new_state["target"],
                    "required_run_rate": new_state["required_run_rate"],
                    "status": new_state["status"],
                    "result": new_state["result"],
                }
                new_ball_payloads.append(payload)
                try:
                    fantasy_evt = award_fantasy_points_for_ball(db, match, row)
                    if fantasy_evt.get("events_awarded", 0) > 0:
                        v2_events.append(fantasy_evt)
                except Exception:
                    pass
                try:
                    notif_evts = generate_notifications_for_ball(db, match, row, prev_state, new_state, False)
                    v2_events.extend(notif_evts)
                except Exception:
                    pass

            if new_ball_rows:
                try:
                    sync_player_statistics(db, match, all_balls, new_state)
                except Exception:
                    pass

            return {
                "new_balls": new_ball_payloads,
                "v2_events": v2_events,
                "score_changed": score_changed or bool(new_ball_rows),
                "state": new_state,
            }


real_match_sync = RealMatchSyncWorker()
