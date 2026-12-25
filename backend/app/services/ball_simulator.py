"""Continuous, persistent cricket ball simulator for the always-live demo match."""
from __future__ import annotations

import asyncio
import logging
import random
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.ball import Ball
from app.models.match import Match
from app.services.ai_commentary import generate_ai_commentary, template_commentary
from app.services.analytics_service import sync_player_statistics
from app.services.cricket_engine import ball_to_dict, compute_match_state, generate_next_delivery
from app.services.fantasy_service import award_fantasy_points_for_ball
from app.services.notification_service import generate_notifications_for_ball
from app.services.poll_service import auto_close_polls_for_state, ensure_default_polls
from app.services.prediction_service import (
    get_leaderboard,
    lock_started_over_predictions,
    settle_completed_over_predictions,
)
from app.services.summary_service import generate_and_cache_summary
from app.services.websocket_manager import ws_manager
from app.services.win_probability import record_win_probability_snapshot

logger = logging.getLogger(__name__)


class BallSimulator:
    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self._match_locks: Dict[str, asyncio.Lock] = {}
        self._rng = random.Random()
        self._background_tasks: set[asyncio.Task] = set()

    def _get_lock(self, match_id: str) -> asyncio.Lock:
        lock = self._match_locks.get(match_id)
        if lock is None:
            lock = asyncio.Lock()
            self._match_locks[match_id] = lock
        return lock

    def ensure_demo_match(self, db: Session) -> Match:
        match = db.query(Match).filter(Match.id == settings.demo_match_id).first()
        if match is None:
            match = Match(
                id=settings.demo_match_id,
                team_a="Mumbai Mavericks",
                team_b="Bengaluru Blazers",
                team_a_short="MUM",
                team_b_short="BLR",
                status="live",
                current_innings=1,
                current_cycle=1,
                overs_limit=settings.demo_overs_limit,
                venue="Krikbuzz Arena, Mumbai",
            )
            db.add(match)
            try:
                db.commit()
                db.refresh(match)
            except IntegrityError:
                # Safe when two backend instances boot concurrently against PostgreSQL
                db.rollback()
                match = db.query(Match).filter(Match.id == settings.demo_match_id).first()
                assert match is not None
        ensure_default_polls(db, match)
        return match

    def _try_acquire_postgres_leader_lock(self, db: Session) -> bool:
        """Use a transaction-free advisory lock on PostgreSQL so only one replica simulates."""
        if db.bind is None or db.bind.dialect.name != "postgresql":
            return True
        locked = db.execute(text("SELECT pg_try_advisory_lock(8842101)")).scalar()
        return bool(locked)

    def _release_postgres_leader_lock(self, db: Session) -> None:
        if db.bind is None or db.bind.dialect.name != "postgresql":
            return
        try:
            db.execute(text("SELECT pg_advisory_unlock(8842101)"))
        except Exception:
            pass

    def _get_next_seq(self, db: Session, match_id: str) -> int:
        max_seq = db.query(func.max(Ball.seq)).filter(Ball.match_id == match_id).scalar()
        return int(max_seq or 0) + 1

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event = asyncio.Event()
        with SessionLocal() as db:
            self.ensure_demo_match(db)
        if settings.simulator_enabled:
            self._task = asyncio.create_task(self._run_loop())
            logger.info(
                "Ball simulator started for match '%s' (interval=%.2fs)",
                settings.demo_match_id,
                settings.simulator_interval_seconds,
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
        for t in list(self._background_tasks):
            t.cancel()
        self._background_tasks.clear()

    async def _run_loop(self) -> None:
        interval = max(0.25, float(settings.simulator_interval_seconds))
        while not self._stop_event.is_set():
            try:
                is_leader = True
                if not settings.is_sqlite:
                    with SessionLocal() as db:
                        is_leader = self._try_acquire_postgres_leader_lock(db)
                        if is_leader:
                            try:
                                await self.step_match(settings.demo_match_id)
                            finally:
                                self._release_postgres_leader_lock(db)
                if settings.is_sqlite:
                    await self.step_match(settings.demo_match_id)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Simulator tick error for '%s': %s", settings.demo_match_id, exc)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass

    async def step_match(
        self,
        match_id: str,
        seed: Optional[int] = None,
        override_delivery_type: Optional[str] = None,
        override_runs: Optional[int] = None,
        override_wicket: Optional[bool] = None,
        reset_cycle: bool = False,
    ) -> Dict[str, Any]:
        """Generate, persist, update predictions, and broadcast a single delivery atomically in seq order."""
        lock = self._get_lock(match_id)
        async with lock:
            rng = random.Random(seed) if seed is not None else self._rng
            result_tuple = (
                await asyncio.to_thread(
                    self._commit_next_ball_sync,
                    match_id,
                    rng,
                    override_delivery_type,
                    override_runs,
                    override_wicket,
                    reset_cycle,
                )
            )
            (
                ball_payload,
                scoreboard_summary,
                over_completed,
                cycle_restarted,
                match_cycle,
                prev_innings,
                prev_over,
                v2_events,
            ) = result_tuple

            # Broadcast immediately (NEVER wait for Gemini commentary!)
            if cycle_restarted:
                await ws_manager.broadcast_event(
                    match_id,
                    {
                        "type": "match_cycle",
                        "match_id": match_id,
                        "cycle": match_cycle,
                        "message": "New live match cycle started!",
                    },
                )

            await ws_manager.broadcast_ball(match_id, ball_payload)

            # Broadcast v2 real-time events (win probability, analytics, fantasy, notifications, polls)
            for evt in v2_events:
                await ws_manager.broadcast_event(match_id, evt)

            # Broadcast leaderboard refresh when an over completes and predictions settle
            if over_completed:
                lb = await asyncio.to_thread(self._fetch_leaderboard_sync, match_id)
                await ws_manager.broadcast_event(
                    match_id,
                    {
                        "type": "leaderboard_update",
                        "match_id": match_id,
                        "innings": prev_innings,
                        "over": prev_over,
                        "leaderboard": [e.model_dump() for e in lb],
                    },
                )
                # Fire-and-forget cached match summary (never delays live ball delivery)
                sum_type = "final" if scoreboard_summary.get("status") == "completed" else "over"
                sum_over = -1 if sum_type == "final" else prev_over
                st = asyncio.create_task(
                    self._generate_summary_async(match_id, sum_type, prev_innings, sum_over)
                )
                self._background_tasks.add(st)
                st.add_done_callback(self._background_tasks.discard)

            # Fire-and-forget async AI commentary enhancement when Gemini key is configured
            if settings.gemini_api_key:
                task = asyncio.create_task(self._enrich_commentary_async(match_id, ball_payload))
                self._background_tasks.add(task)
                task.add_done_callback(self._background_tasks.discard)

            return {"ball": ball_payload, "scoreboard": scoreboard_summary}

    def _fetch_leaderboard_sync(self, match_id: str):
        with SessionLocal() as db:
            return get_leaderboard(db, match_id)

    def _commit_next_ball_sync(
        self,
        match_id: str,
        rng: random.Random,
        override_delivery_type: Optional[str],
        override_runs: Optional[int],
        override_wicket: Optional[bool],
        reset_cycle: bool,
    ) -> tuple[Dict[str, Any], Dict[str, Any], bool, bool, int, int, int]:
        with SessionLocal() as db:
            match = db.query(Match).filter(Match.id == match_id).first()
            if match is None:
                raise ValueError(f"Match '{match_id}' not found.")

            cycle_restarted = False
            if reset_cycle:
                match.current_cycle += 1
                match.current_innings = 1
                match.status = "live"
                db.commit()
                db.refresh(match)
                cycle_restarted = True

            balls = (
                db.query(Ball)
                .filter(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
                .order_by(Ball.seq.asc())
                .all()
            )
            state = compute_match_state(
                team_a=match.team_a,
                team_b=match.team_b,
                overs_limit=match.overs_limit,
                balls=balls,
                match_id=match.id,
                status=match.status,
                venue=match.venue,
                current_cycle=match.current_cycle,
                team_a_short=match.team_a_short,
                team_b_short=match.team_b_short,
            )

            # Continuous loop: if match is complete, automatically start next cycle with seq strictly increasing
            if state["status"] == "completed":
                match.current_cycle += 1
                match.current_innings = 1
                match.status = "live"
                db.commit()
                db.refresh(match)
                cycle_restarted = True
                balls = []
                state = compute_match_state(
                    team_a=match.team_a,
                    team_b=match.team_b,
                    overs_limit=match.overs_limit,
                    balls=[],
                    match_id=match.id,
                    status=match.status,
                    venue=match.venue,
                    current_cycle=match.current_cycle,
                    team_a_short=match.team_a_short,
                    team_b_short=match.team_b_short,
                )

            delivery = generate_next_delivery(
                state,
                rng=rng,
                override_delivery_type=override_delivery_type,
                override_runs=override_runs,
                override_wicket=override_wicket,
            )

            seq = self._get_next_seq(db, match.id)
            now = datetime.now(timezone.utc)

            temp_dict = {
                "over": delivery["over_number"],
                "ball": delivery["ball_number"],
                "bowler": delivery["bowler"],
                "striker": delivery["striker"],
                "delivery_type": delivery["delivery_type"],
                "runs": delivery["runs"],
                "extras": delivery["extras"],
                "wicket": delivery["wicket"],
                "wicket_type": delivery["wicket_type"],
            }
            initial_commentary = template_commentary(temp_dict)

            ball_row = Ball(
                match_id=match.id,
                cycle=match.current_cycle,
                seq=seq,
                innings=delivery["innings"],
                over_number=delivery["over_number"],
                ball_number=delivery["ball_number"],
                runs=delivery["runs"],
                extras=delivery["extras"],
                total_runs=delivery["total_runs"],
                wicket=delivery["wicket"],
                delivery_type=delivery["delivery_type"],
                striker=delivery["striker"],
                non_striker=delivery["non_striker"],
                bowler=delivery["bowler"],
                batsman_out=delivery["batsman_out"],
                wicket_type=delivery["wicket_type"],
                commentary=initial_commentary,
                timestamp=now,
            )
            db.add(ball_row)
            db.commit()
            db.refresh(ball_row)

            # Lock predictions for this over once its first ball is bowled
            lock_started_over_predictions(db, match.id, match.current_cycle, delivery["innings"], delivery["over_number"])

            # Recompute authoritative match state from persisted balls
            balls.append(ball_row)
            new_state = compute_match_state(
                team_a=match.team_a,
                team_b=match.team_b,
                overs_limit=match.overs_limit,
                balls=balls,
                match_id=match.id,
                status=match.status,
                venue=match.venue,
                current_cycle=match.current_cycle,
                team_a_short=match.team_a_short,
                team_b_short=match.team_b_short,
            )

            # Keep Match metadata synchronized with derived state
            changed = False
            if match.current_innings != new_state["current_innings"]:
                match.current_innings = new_state["current_innings"]
                changed = True
            if match.status != new_state["status"]:
                match.status = new_state["status"]
                changed = True
            if changed:
                db.commit()

            # Settle predictions if over completed OR innings ended early (all out / chase completed)
            over_completed = bool(delivery["completed_over"]) or (
                new_state["current_innings"] != delivery["innings"]
            ) or (new_state["status"] == "completed")
            if over_completed:
                settle_completed_over_predictions(
                    db, match.id, match.current_cycle, delivery["innings"], delivery["over_number"]
                )

            # Build Krikbuzz Live 2.0 real-time events (all persisted & idempotent)
            v2_events: List[Dict[str, Any]] = []
            try:
                wp_evt = record_win_probability_snapshot(db, new_state)
                v2_events.append(wp_evt)
            except Exception as exc:
                logger.debug("Win probability snapshot skipped: %s", exc)

            try:
                fantasy_evt = award_fantasy_points_for_ball(db, match, ball_row)
                if fantasy_evt.get("events_awarded", 0) > 0:
                    v2_events.append(fantasy_evt)
            except Exception as exc:
                logger.debug("Fantasy points update skipped: %s", exc)

            try:
                notif_evts = generate_notifications_for_ball(db, match, ball_row, state, new_state, over_completed)
                v2_events.extend(notif_evts)
            except Exception as exc:
                logger.debug("Notification generation skipped: %s", exc)

            try:
                closed_polls = auto_close_polls_for_state(db, match, new_state)
                v2_events.extend(closed_polls)
            except Exception as exc:
                logger.debug("Poll auto-close check skipped: %s", exc)

            if over_completed or cycle_restarted or ball_row.wicket:
                try:
                    sync_player_statistics(db, match, balls, new_state)
                except Exception as exc:
                    logger.debug("Player stats sync skipped: %s", exc)

            if cycle_restarted:
                try:
                    ensure_default_polls(db, match)
                except Exception as exc:
                    logger.debug("Default polls seed skipped: %s", exc)

            v2_events.append(
                {
                    "type": "analytics_update",
                    "match_id": match.id,
                    "cycle": match.current_cycle,
                    "seq": seq,
                    "run_rate": new_state["run_rate"],
                    "required_run_rate": new_state["required_run_rate"],
                    "total_runs": new_state["total_runs"],
                    "total_wickets": new_state["total_wickets"],
                    "overs": new_state["overs"],
                }
            )

            payload = ball_to_dict(ball_row)
            payload["cycle"] = match.current_cycle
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
                "next_predictable_over": new_state["next_predictable_over"],
            }

            return (
                payload,
                payload["scoreboard"],
                over_completed,
                cycle_restarted,
                match.current_cycle,
                delivery["innings"],
                delivery["over_number"],
                v2_events,
            )

    async def _generate_summary_async(
        self, match_id: str, summary_type: str, innings: int, over_number: int
    ) -> None:
        try:
            def _load_and_build():
                with SessionLocal() as db:
                    match = db.query(Match).filter(Match.id == match_id).first()
                    if match is None:
                        return None
                    balls = (
                        db.query(Ball)
                        .filter(Ball.match_id == match.id, Ball.cycle == match.current_cycle)
                        .order_by(Ball.seq.asc())
                        .all()
                    )
                    state = compute_match_state(
                        team_a=match.team_a,
                        team_b=match.team_b,
                        overs_limit=match.overs_limit,
                        balls=balls,
                        match_id=match.id,
                        status=match.status,
                        venue=match.venue,
                        current_cycle=match.current_cycle,
                        team_a_short=match.team_a_short,
                        team_b_short=match.team_b_short,
                    )
                    return match, balls, state

            loaded = await asyncio.to_thread(_load_and_build)
            if not loaded:
                return
            match, balls, state = loaded
            with SessionLocal() as db:
                match_db = db.query(Match).filter(Match.id == match_id).first()
                if match_db is None:
                    return
                summary = await generate_and_cache_summary(
                    db=db,
                    match=match_db,
                    balls=balls,
                    state=state,
                    summary_type=summary_type,
                    innings=innings,
                    over_number=over_number,
                )
            await ws_manager.broadcast_event(match_id, summary)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.debug("Async summary generation failed: %s", exc)

    async def _enrich_commentary_async(self, match_id: str, ball_payload: Dict[str, Any]) -> None:
        try:
            ai_line = await generate_ai_commentary(ball_payload)
            if not ai_line or ai_line == ball_payload.get("commentary"):
                return
            seq = int(ball_payload["seq"])
            await asyncio.to_thread(self._save_commentary_sync, match_id, seq, ai_line)
            await ws_manager.broadcast_event(
                match_id,
                {
                    "type": "commentary_update",
                    "match_id": match_id,
                    "seq": seq,
                    "commentary": ai_line,
                },
            )
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.debug("Async commentary enrichment failed: %s", exc)

    def _save_commentary_sync(self, match_id: str, seq: int, commentary: str) -> None:
        with SessionLocal() as db:
            row = db.query(Ball).filter(Ball.match_id == match_id, Ball.seq == seq).first()
            if row:
                row.commentary = commentary
                db.commit()


ball_simulator = BallSimulator()
