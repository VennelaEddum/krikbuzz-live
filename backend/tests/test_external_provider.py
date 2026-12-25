"""Tests for external cricket data provider abstraction, CricketData.org adapter, and sync worker.

NOTE: These tests use mocked HTTP transports (`httpx.MockTransport`) because no live
CricketData.org API key is configured in this environment. They verify contract parsing,
error/rate-limit handling, deduplication, zero fabrication, RBAC, and WebSocket events.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.database import SessionLocal, init_db, reconfigure_database
from app.main import app
from app.models.ball import Ball
from app.models.match import Match
from app.services.auth_service import ensure_admin_user
from app.services.providers.base import (
    NormalizedDelivery,
    NormalizedMatchSnapshot,
    NormalizedMatchSummary,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderSchemaError,
    ProviderUnavailableError,
)
from app.services.providers.cricketdata_provider import CricketDataProviderAdapter
from app.services.providers.registry import provider_registry
from app.services.real_match_sync import real_match_sync, upsert_tracked_match
from app.services.websocket_manager import ws_manager


def _mock_transport(handler):
    return httpx.MockTransport(handler)


SAMPLE_SCORECARD_RESPONSE = {
    "status": "success",
    "info": {"hitsToday": 5, "hitsUsed": 5, "hitsLimit": 100},
    "data": {
        "id": "ext-ipl-2026-01",
        "name": "Mumbai Indians vs Chennai Super Kings, 1st Match",
        "matchType": "t20",
        "status": "Chennai Super Kings need 42 runs in 24 balls",
        "venue": "Wankhede Stadium, Mumbai",
        "dateTimeGMT": "2026-04-01T14:00:00",
        "teams": ["Mumbai Indians", "Chennai Super Kings"],
        "teamInfo": [
            {"name": "Mumbai Indians", "shortname": "MI"},
            {"name": "Chennai Super Kings", "shortname": "CSK"},
        ],
        "matchStarted": True,
        "matchEnded": False,
        "score": [
            {"r": 182, "w": 6, "o": 20.0, "inning": "Mumbai Indians Inning 1"},
            {"r": 141, "w": 4, "o": 16.0, "inning": "Chennai Super Kings Inning 1"},
        ],
        "scorecard": [
            {"inning": "Mumbai Indians Inning 1", "batting": [], "bowling": []},
            {
                "inning": "Chennai Super Kings Inning 1",
                "extras": {"r": 8, "w": 4, "nb": 1, "b": 1, "lb": 2},
                "batting": [
                    {
                        "batsman": {"name": "R. Gaikwad"},
                        "r": 64,
                        "b": 42,
                        "4s": 7,
                        "6s": 2,
                        "sr": 152.38,
                        "dismissal-text": "c Hardik b Bumrah",
                    },
                    {
                        "batsman": {"name": "S. Dube"},
                        "r": 38,
                        "b": 22,
                        "4s": 2,
                        "6s": 3,
                        "sr": 172.73,
                        "dismissal-text": "not out",
                    },
                    {
                        "batsman": {"name": "M. Dhoni"},
                        "r": 12,
                        "b": 7,
                        "4s": 1,
                        "6s": 1,
                        "sr": 171.43,
                        "dismissal-text": "batting",
                    },
                ],
                "bowling": [
                    {
                        "bowler": {"name": "J. Bumrah"},
                        "o": 3.0,
                        "m": 0,
                        "r": 21,
                        "w": 2,
                        "eco": 7.0,
                        "wd": 1,
                        "nb": 0,
                        "0s": 9,
                    }
                ],
            },
        ],
    },
}


class _FakeBBBProvider:
    name = "cricketdata"
    supports_ball_by_ball = True

    def __init__(self, snapshots):
        self._snapshots = list(snapshots)
        self._idx = 0

    def is_configured(self):
        return True

    def get_quota_status(self):
        return {"provider": self.name, "configured": True, "hits_today": self._idx + 1, "hits_limit": 100}

    async def list_matches(self):
        return [self._snapshots[0].summary]

    async def fetch_match_snapshot(self, external_match_id: str):
        snap = self._snapshots[min(self._idx, len(self._snapshots) - 1)]
        self._idx += 1
        if isinstance(snap, Exception):
            raise snap
        return snap


class TestExternalCricketProviders(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._db_path = Path(self._tmpdir.name) / "provider_test.db"
        reconfigure_database(f"sqlite:///{self._db_path.as_posix()}")
        init_db()
        provider_registry.reset()
        real_match_sync._backoff_until = None
        real_match_sync._last_worker_error = None
        self._orig_sim = settings.simulator_enabled
        self._orig_provider = settings.cricket_data_provider
        self._orig_key = settings.cricket_api_key
        settings.simulator_enabled = False
        settings.cricket_data_provider = "demo"
        settings.cricket_api_key = None

        with SessionLocal() as db:
            ensure_admin_user(db, email="admin@test.local", password="AdminPassword123!", name="Admin")

        self.client = TestClient(app)
        self.client.__enter__()

        login_admin = self.client.post(
            "/api/auth/login",
            json={"email": "admin@test.local", "password": "AdminPassword123!"},
        )
        self.assertEqual(login_admin.status_code, 200)
        self.admin_headers = {"Authorization": f"Bearer {login_admin.json()['token']}"}

        signup_fan = self.client.post(
            "/api/auth/signup",
            json={"email": "fan@test.local", "password": "FanPassword123!", "name": "Fan"},
        )
        self.assertEqual(signup_fan.status_code, 200)
        self.fan_headers = {"Authorization": f"Bearer {signup_fan.json()['token']}"}

    def tearDown(self) -> None:
        provider_registry.reset()
        real_match_sync._backoff_until = None
        settings.simulator_enabled = self._orig_sim
        settings.cricket_data_provider = self._orig_provider
        settings.cricket_api_key = self._orig_key
        self.client.__exit__(None, None, None)
        from app import database as db_mod
        db_mod.engine.dispose()
        self._tmpdir.cleanup()

    def test_demo_mode_without_api_key_and_no_secrets_exposed(self) -> None:
        status_res = self.client.get("/api/providers/status")
        self.assertEqual(status_res.status_code, 200)
        body = status_res.json()
        self.assertEqual(body["mode"], "demo")
        self.assertFalse(body["external_configured"])
        self.assertNotIn("api_key", json.dumps(body).lower())

        demo_res = self.client.get("/api/matches/demo")
        self.assertEqual(demo_res.status_code, 200)
        demo = demo_res.json()
        self.assertEqual(demo["provider"], "demo")
        self.assertTrue(demo["is_demo_data"])
        self.assertEqual(demo["source_label"], "DEMO SIMULATOR")
        self.assertTrue(demo["has_ball_by_ball"])

        # Public/fan access denied for admin provider routes
        self.assertEqual(self.client.get("/api/providers/matches").status_code, 401)
        self.assertEqual(self.client.get("/api/providers/matches", headers=self.fan_headers).status_code, 403)
        # Admin gets helpful 400 when no external provider is enabled
        self.assertEqual(self.client.get("/api/providers/matches", headers=self.admin_headers).status_code, 400)

    def test_auth_error_and_secret_redaction(self) -> None:
        secret_key = "SUPER_SECRET_CRICKET_KEY_98765"

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"status": "failure", "reason": f"Invalid API Key {secret_key}"},
            )

        adapter = CricketDataProviderAdapter(api_key=secret_key, transport=_mock_transport(handler))
        with self.assertRaises(ProviderAuthError) as ctx:
            asyncio.run(adapter.list_matches())
        self.assertNotIn(secret_key, str(ctx.exception))
        self.assertNotIn(secret_key, json.dumps(adapter.get_quota_status()))

        # Placeholder key counts as unconfigured
        placeholder = CricketDataProviderAdapter(api_key="your_api_key")
        self.assertFalse(placeholder.is_configured())

    def test_rate_limit_timeout_and_malformed_schema(self) -> None:
        def rate_limit_handler(_req: httpx.Request) -> httpx.Response:
            return httpx.Response(429, headers={"Retry-After": "120"}, json={"status": "failure"})

        rl_adapter = CricketDataProviderAdapter(api_key="valid-test-key-1234", transport=_mock_transport(rate_limit_handler))
        with self.assertRaises(ProviderRateLimitError) as ctx:
            asyncio.run(rl_adapter.list_matches())
        self.assertEqual(ctx.exception.retry_after_seconds, 120)
        self.assertTrue(rl_adapter.get_quota_status()["rate_limited"])

        def timeout_handler(_req: httpx.Request) -> httpx.Response:
            raise httpx.TimeoutException("upstream timed out")

        to_adapter = CricketDataProviderAdapter(api_key="valid-test-key-1234", transport=_mock_transport(timeout_handler))
        with self.assertRaises(ProviderUnavailableError):
            asyncio.run(to_adapter.list_matches())

        def bad_json_handler(_req: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text="<html>not json</html>")

        bj_adapter = CricketDataProviderAdapter(api_key="valid-test-key-1234", transport=_mock_transport(bad_json_handler))
        with self.assertRaises(ProviderSchemaError):
            asyncio.run(bj_adapter.list_matches())

    def test_scorecard_only_sync_no_fake_balls_and_simulate_blocked(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if "currentMatches" in request.url.path:
                return httpx.Response(
                    200,
                    json={"status": "success", "data": [SAMPLE_SCORECARD_RESPONSE["data"]]},
                )
            return httpx.Response(200, json=SAMPLE_SCORECARD_RESPONSE)

        adapter = CricketDataProviderAdapter(
            api_key="valid-test-key-1234",
            is_delayed_tier=True,
            try_ball_by_ball=False,
            transport=_mock_transport(handler),
        )
        provider_registry.set_external_provider_for_testing(adapter)

        events_seen = []

        async def _capture(match_id, payload):
            events_seen.append((match_id, payload))

        with patch.object(ws_manager, "broadcast_event", side_effect=_capture):
            track_res = self.client.post(
                "/api/providers/matches/ext-ipl-2026-01/track",
                headers=self.admin_headers,
            )
            self.assertEqual(track_res.status_code, 201)
            match_id = track_res.json()["match_id"]
            self.assertFalse(track_res.json()["is_demo_data"])
            self.assertFalse(track_res.json()["has_ball_by_ball"])
            self.assertEqual(track_res.json()["sync_status"], "delayed")

        # Verify ZERO fake balls were inserted into DB
        with SessionLocal() as db:
            ball_count = db.query(Ball).filter(Ball.match_id == match_id).count()
            self.assertEqual(ball_count, 0)

        # Verify GET /api/matches/{id} exposes authoritative provider scorecard
        detail_res = self.client.get(f"/api/matches/{match_id}")
        self.assertEqual(detail_res.status_code, 200)
        detail = detail_res.json()
        self.assertEqual(detail["total_runs"], 141)
        self.assertEqual(detail["total_wickets"], 4)
        self.assertEqual(detail["overs"], "16.0")
        self.assertEqual(detail["target"], 183)
        self.assertEqual(detail["runs_needed"], 42)
        self.assertFalse(detail["is_demo_data"])
        self.assertFalse(detail["has_ball_by_ball"])
        self.assertEqual(detail["source_label"], "CRICKETDATA (DELAYED)")
        self.assertEqual(len(detail["batting_card"]), 3)
        self.assertEqual(len(detail["bowling_card"]), 1)

        # Win probability uses authoritative score (never 0/0)
        wp_res = self.client.get(f"/api/matches/{match_id}/win-probability")
        self.assertEqual(wp_res.status_code, 200)
        self.assertEqual(wp_res.json()["current"]["model_type"], "deterministic_baseline")
        self.assertEqual(wp_res.json()["current"]["factors"]["target"], 183)

        # Simulator MUST reject fake deliveries on a real match
        sim_res = self.client.post(f"/api/matches/{match_id}/simulate", headers=self.admin_headers)
        self.assertEqual(sim_res.status_code, 400)

        # WebSocket emitted match_update + win_probability_update + analytics_update
        event_types = [p.get("type") for _, p in events_seen]
        self.assertIn("match_update", event_types)
        self.assertIn("win_probability_update", event_types)
        self.assertIn("analytics_update", event_types)

    def test_genuine_bbb_deduplication_and_rate_limit_preserves_state(self) -> None:
        summary = NormalizedMatchSummary(
            provider="cricketdata",
            external_match_id="bbb-match-99",
            name="India vs Australia",
            team_a="India",
            team_b="Australia",
            team_a_short="IND",
            team_b_short="AUS",
            status="live",
            venue="MCG",
            is_delayed=False,
        )
        d1 = NormalizedDelivery(
            external_event_key="cd:bbb-99:1",
            innings=1,
            over_number=0,
            ball_number=1,
            runs=4,
            extras=0,
            total_runs=4,
            wicket=False,
            delivery_type="legal",
            striker="V. Kohli",
            non_striker="R. Sharma",
            bowler="M. Starc",
            commentary="Cover drive for four.",
        )
        d2 = NormalizedDelivery(
            external_event_key="cd:bbb-99:2",
            innings=1,
            over_number=0,
            ball_number=2,
            runs=0,
            extras=0,
            total_runs=0,
            wicket=True,
            delivery_type="legal",
            striker="V. Kohli",
            non_striker="R. Sharma",
            bowler="M. Starc",
            batsman_out="V. Kohli",
            wicket_type="bowled",
            commentary="Clean bowled!",
        )
        snap1 = NormalizedMatchSnapshot(
            summary=summary,
            batting_team="India",
            bowling_team="Australia",
            total_runs=4,
            total_wickets=0,
            legal_balls=1,
            overs="0.1",
            run_rate=24.0,
            deliveries=[d1],
            has_ball_by_ball=True,
        )
        # Second sync re-sends d1 (duplicate!) plus new delayed d2
        snap2 = NormalizedMatchSnapshot(
            summary=summary,
            batting_team="India",
            bowling_team="Australia",
            total_runs=4,
            total_wickets=1,
            legal_balls=2,
            overs="0.2",
            run_rate=12.0,
            deliveries=[d1, d2],
            has_ball_by_ball=True,
        )
        fake = _FakeBBBProvider([snap1, snap2, ProviderRateLimitError("quota hit", retry_after_seconds=60)])

        with SessionLocal() as db:
            match = upsert_tracked_match(db, summary)
            match_id = match.id

        balls_broadcast = []

        async def _cap_ball(_mid, payload):
            balls_broadcast.append(payload)

        async def _cap_evt(_mid, _payload):
            pass

        with patch.object(ws_manager, "broadcast_ball", side_effect=_cap_ball), \
             patch.object(ws_manager, "broadcast_event", side_effect=_cap_evt):
            r1 = asyncio.run(real_match_sync.sync_match(match_id, provider=fake))
            r2 = asyncio.run(real_match_sync.sync_match(match_id, provider=fake))
            r3 = asyncio.run(real_match_sync.sync_match(match_id, provider=fake))

        self.assertEqual(r1["new_deliveries"], 1)
        self.assertEqual(r2["new_deliveries"], 1)  # d1 deduplicated!
        self.assertEqual(r3["status"], "rate_limited")
        self.assertEqual([b["seq"] for b in balls_broadcast], [1, 2])

        # Previous valid score MUST be preserved after rate limit error
        detail = self.client.get(f"/api/matches/{match_id}").json()
        self.assertEqual(detail["total_runs"], 4)
        self.assertEqual(detail["total_wickets"], 1)
        self.assertEqual(detail["overs"], "0.2")
        self.assertEqual(detail["sync_status"], "rate_limited")

        with SessionLocal() as db:
            rows = db.query(Ball).filter(Ball.match_id == match_id).order_by(Ball.seq.asc()).all()
            self.assertEqual([r.seq for r in rows], [1, 2])
            self.assertEqual([r.external_event_key for r in rows], ["cd:bbb-99:1", "cd:bbb-99:2"])


if __name__ == "__main__":
    unittest.main()
