"""Real-server WebSocket QA tests:
1. 50 simultaneous WebSocket clients against a real Uvicorn server.
2. Every client receives every ball in < 1 second.
3. Reconnection replay (?since=N) with zero missing or duplicate sequence numbers,
   including mid-replay concurrent broadcasts.
"""
from __future__ import annotations

import asyncio
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path

import httpx
import uvicorn
import websockets

from app.config import settings
from app.database import SessionLocal, init_db, reconfigure_database
from app.main import app
from app.models import Ball, ChatMessage, Match, Prediction, User
from app.services.auth_service import ensure_admin_user
from app.services.ball_simulator import ball_simulator
from app.services.chat_service import chat_rate_limiter


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class TestWebSocketAnd50ClientLoad(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmpdir.name) / "ws_load.db"
        settings.simulator_enabled = False
        settings.gemini_api_key = None
        settings.redis_url = None
        reconfigure_database(f"sqlite:///{db_path.as_posix()}")
        init_db()
        chat_rate_limiter.reset()
        with SessionLocal() as db:
            db.query(ChatMessage).delete()
            db.query(Prediction).delete()
            db.query(Ball).delete()
            db.query(Match).delete()
            db.query(User).delete()
            db.commit()
            ball_simulator.ensure_demo_match(db)
            ensure_admin_user(db, "admin@ws.test", "adminpass123", "WS Admin")

        self.port = _free_port()
        self.base_http = f"http://127.0.0.1:{self.port}"
        self.base_ws = f"ws://127.0.0.1:{self.port}"

        config = uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="error")
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()

        # Wait until healthy
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                r = httpx.get(f"{self.base_http}/api/health", timeout=1.0)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise RuntimeError("Test Uvicorn server failed to start.")

        login = httpx.post(f"{self.base_http}/api/auth/login", json={"email": "admin@ws.test", "password": "adminpass123"})
        self.admin_token = login.json()["token"]

    def tearDown(self) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=5)
        from app.database import engine
        engine.dispose()
        try:
            self.tmpdir.cleanup()
        except OSError:
            pass

    def test_50_concurrent_ws_clients_latency_and_replay(self) -> None:
        async def _run():
            headers = {"Authorization": f"Bearer {self.admin_token}"}
            async with httpx.AsyncClient(base_url=self.base_http, timeout=15.0) as client:
                # Seed 5 historical balls first
                seed_resp = await client.post("/api/matches/demo/simulate", json={"count": 5, "seed": 100}, headers=headers)
                assert seed_resp.status_code == 200

                # Open 50 concurrent WebSocket clients starting from since=5
                ws_url = f"{self.base_ws}/ws?matchId=demo&since=5"
                clients = await asyncio.gather(*[websockets.connect(ws_url, open_timeout=10) for _ in range(50)])
                await asyncio.sleep(0.15)  # allow all 50 registrations to complete

                # Broadcast 5 live balls and measure max delivery latency across all 50 clients
                latencies_ms = []
                received_seqs = [[] for _ in range(50)]

                for expected_seq in range(6, 11):
                    t0 = time.perf_counter()
                    r = await client.post("/api/matches/demo/simulate", json={"count": 1, "seed": 200 + expected_seq}, headers=headers)
                    assert r.status_code == 200

                    async def _recv_ball(idx: int, ws):
                        while True:
                            raw = await asyncio.wait_for(ws.recv(), timeout=5.0)
                            msg = json.loads(raw)
                            if msg.get("type") == "ball":
                                dt_ms = (time.perf_counter() - t0) * 1000.0
                                received_seqs[idx].append(int(msg["seq"]))
                                return dt_ms

                    ball_latencies = await asyncio.gather(*[_recv_ball(i, ws) for i, ws in enumerate(clients)])
                    latencies_ms.extend(ball_latencies)

                await asyncio.gather(*[ws.close() for ws in clients])

                max_latency_ms = max(latencies_ms)
                avg_latency_ms = sum(latencies_ms) / len(latencies_ms)
                print(
                    f"\n[QA LOAD RESULT] 50 concurrent WS clients x 5 live balls = 250 deliveries | "
                    f"avg={avg_latency_ms:.1f}ms max={max_latency_ms:.1f}ms"
                )

                # Assert every single client got exact [6, 7, 8, 9, 10] with NO gaps and NO duplicates
                for seqs in received_seqs:
                    assert seqs == [6, 7, 8, 9, 10], f"Client received unexpected seqs: {seqs}"
                # Assert under 1000ms requirement
                assert max_latency_ms < 1000.0, f"Max latency {max_latency_ms:.1f}ms exceeded 1000ms!"

                # Reconnection replay test: client reconnects with since=3 while live balls 11..15 are fired concurrently
                replay_ws = await websockets.connect(f"{self.base_ws}/ws?matchId=demo&since=3", open_timeout=10)
                replay_seqs = []

                async def _collector():
                    while len(replay_seqs) < 12:  # expects seq 4..15 inclusive (12 balls)
                        raw = await asyncio.wait_for(replay_ws.recv(), timeout=5.0)
                        msg = json.loads(raw)
                        if msg.get("type") == "ball":
                            replay_seqs.append(int(msg["seq"]))

                collector_task = asyncio.create_task(_collector())
                # Fire 5 more live balls during/right after replay
                live_resp = await client.post("/api/matches/demo/simulate", json={"count": 5, "seed": 500}, headers=headers)
                assert live_resp.status_code == 200
                await collector_task
                await replay_ws.close()

                # Strictly [4, 5, 6, ..., 15] — ZERO gaps, ZERO duplicates!
                assert replay_seqs == list(range(4, 16)), f"Replay seq mismatch: {replay_seqs}"
                print(f"[QA REPLAY RESULT] Reconnect from since=3 during live burst received exact seqs {replay_seqs[0]}..{replay_seqs[-1]} (0 gaps, 0 duplicates)")

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
