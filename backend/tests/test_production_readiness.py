"""Production readiness & multi-instance Redis Pub/Sub verification tests."""
from __future__ import annotations

import asyncio
import json
import unittest
from pathlib import Path

from app.config import Settings, normalize_database_url
from app.services.websocket_manager import WebSocketManager
from tests.helpers import TestEnvironment

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class _FakeRedisPubSub:
    def __init__(self, broker: "_FakeRedisBroker") -> None:
        self.broker = broker
        self.queue: asyncio.Queue = asyncio.Queue()
        self.patterns: set[str] = set()

    async def psubscribe(self, pattern: str) -> None:
        self.patterns.add(pattern)
        self.broker.subscribers.append(self)

    async def punsubscribe(self, _pattern: str) -> None:
        if self in self.broker.subscribers:
            self.broker.subscribers.remove(self)

    async def listen(self):
        while True:
            msg = await self.queue.get()
            yield msg

    async def aclose(self) -> None:
        if self in self.broker.subscribers:
            self.broker.subscribers.remove(self)


class _FakeRedisBroker:
    def __init__(self) -> None:
        self.subscribers: list[_FakeRedisPubSub] = []

    def client(self) -> "_FakeRedisClient":
        return _FakeRedisClient(self)


class _FakeRedisClient:
    def __init__(self, broker: _FakeRedisBroker) -> None:
        self.broker = broker

    def pubsub(self) -> _FakeRedisPubSub:
        return _FakeRedisPubSub(self.broker)

    async def publish(self, channel: str, data: str) -> int:
        count = 0
        for sub in list(self.broker.subscribers):
            if channel.startswith("krikbuzz:match:"):
                await sub.queue.put({"type": "pmessage", "channel": channel, "data": data})
                count += 1
        return count

    async def aclose(self) -> None:
        pass


class _MockWebSocket:
    def __init__(self) -> None:
        self.accepted = False
        self.sent: list[dict] = []

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, payload: dict) -> None:
        self.sent.append(payload)


class TestProductionReadiness(unittest.TestCase):
    def test_postgres_url_normalization(self) -> None:
        self.assertEqual(
            normalize_database_url("postgres://u:p@host:5432/db"),
            "postgresql+psycopg://u:p@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("postgresql://u:p@host:5432/db"),
            "postgresql+psycopg://u:p@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("sqlite:///./test.db"),
            "sqlite:///./test.db",
        )

    def test_production_config_validation(self) -> None:
        insecure = Settings(
            environment="production",
            jwt_secret_key="change-me-short",
            cors_origins="*",
            database_url="sqlite:///./local.db",
        )
        issues = insecure.validate_production_config()
        self.assertEqual(len(issues), 3)
        self.assertTrue(any("JWT_SECRET_KEY" in i for i in issues))
        self.assertTrue(any("CORS_ORIGINS" in i for i in issues))
        self.assertTrue(any("PostgreSQL" in i for i in issues))

        secure = Settings(
            environment="production",
            jwt_secret_key="a" * 48,
            cors_origins="https://krikbuzz.example.com",
            database_url="postgresql://user:pass@db.example.com:5432/krikbuzz",
        )
        self.assertEqual(secure.validate_production_config(), [])

    def test_two_instance_redis_pubsub_cross_broadcast_and_replay(self) -> None:
        """Simulate two independent FastAPI backend instances sharing a Redis Pub/Sub broker."""

        async def _run() -> None:
            broker = _FakeRedisBroker()
            instance_a = WebSocketManager()
            instance_b = WebSocketManager()

            instance_a._redis_client = broker.client()
            instance_b._redis_client = broker.client()

            task_a = asyncio.create_task(instance_a._redis_listen_loop())
            task_b = asyncio.create_task(instance_b._redis_listen_loop())
            await asyncio.sleep(0.05)

            # Shared DB history
            history = [
                {"type": "ball", "seq": 1, "match_id": "demo", "runs": 1},
                {"type": "ball", "seq": 2, "match_id": "demo", "runs": 4},
            ]

            def fetch_missed(_mid: str, since: int):
                return [b for b in history if b["seq"] > since]

            ws_a = _MockWebSocket()
            ws_b = _MockWebSocket()

            client_a = await instance_a.connect_and_replay(ws_a, "demo", since=0, fetch_missed_balls=fetch_missed)
            # Client B reconnects on the OTHER instance with since=1!
            client_b = await instance_b.connect_and_replay(ws_b, "demo", since=1, fetch_missed_balls=fetch_missed)

            # Publish ball #3 and a chat event ONLY from Instance A
            ball3 = {"type": "ball", "seq": 3, "match_id": "demo", "runs": 6}
            chat1 = {"type": "chat", "id": 10, "match_id": "demo", "text": "Huge six!"}
            await instance_a.broadcast_ball("demo", ball3)
            await instance_a.broadcast_event("demo", chat1)

            # Wait briefly for pubsub fanout & sender loops
            await asyncio.sleep(0.1)

            a_seqs = [m["seq"] for m in ws_a.sent if m.get("type") == "ball"]
            b_seqs = [m["seq"] for m in ws_b.sent if m.get("type") == "ball"]
            a_chats = [m["text"] for m in ws_a.sent if m.get("type") == "chat"]
            b_chats = [m["text"] for m in ws_b.sent if m.get("type") == "chat"]

            await instance_a.disconnect(client_a)
            await instance_b.disconnect(client_b)
            task_a.cancel()
            task_b.cancel()
            for t in (task_a, task_b):
                try:
                    await t
                except asyncio.CancelledError:
                    pass

            self.assertEqual(a_seqs, [1, 2, 3])
            self.assertEqual(b_seqs, [2, 3])  # Replayed seq 2, received live seq 3 from Instance A!
            self.assertEqual(a_chats, ["Huge six!"])
            self.assertEqual(b_chats, ["Huge six!"])

        asyncio.run(_run())

    def test_status_endpoint_no_secrets_and_instance_id(self) -> None:
        env = TestEnvironment()
        client = env.setup()
        try:
            resp = client.get("/api/status")
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["status"], "ok")
            self.assertIn("instance_id", body)
            self.assertIn("redis_connected", body)
            raw = json.dumps(body).lower()
            self.assertNotIn("secret", raw)
            self.assertNotIn("password", raw)
            self.assertNotIn("api_key", raw)
            self.assertNotIn("database_url", raw)
        finally:
            env.teardown()

    def test_large_replay_over_2500_balls_never_drops_socket(self) -> None:
        """Regression test for live bug: replay > outbound queue maxsize must NOT close the socket."""

        async def _run() -> None:
            manager = WebSocketManager()
            ws = _MockWebSocket()
            total_history = 2500

            def fetch_missed(_mid: str, since: int):
                return [{"type": "ball", "seq": i, "match_id": "demo", "runs": 1} for i in range(since + 1, total_history + 1)]

            client = await manager.connect_and_replay(ws, "demo", since=0, fetch_missed_balls=fetch_missed)
            # Wait briefly for sender loop to drain all 2500 messages
            for _ in range(50):
                if len(ws.sent) >= total_history:
                    break
                await asyncio.sleep(0.05)

            self.assertFalse(client.closed, "Client socket must stay open during large historical replay.")
            self.assertEqual(len(ws.sent), total_history)
            self.assertEqual(ws.sent[0]["seq"], 1)
            self.assertEqual(ws.sent[-1]["seq"], total_history)
            await manager.disconnect(client)

        asyncio.run(_run())

    def test_nginx_proxy_has_websocket_upgrade_and_security_headers(self) -> None:
        nginx_conf = (PROJECT_ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
        self.assertIn("location /api/", nginx_conf)
        self.assertIn("location /ws", nginx_conf)
        self.assertIn("proxy_http_version 1.1", nginx_conf)
        self.assertIn("Upgrade $http_upgrade", nginx_conf)
        self.assertIn('Connection "upgrade"', nginx_conf)
        self.assertIn("proxy_read_timeout 3600s", nginx_conf)
        self.assertIn("X-Content-Type-Options", nginx_conf)
        self.assertIn("X-Frame-Options", nginx_conf)
        self.assertIn("location = /healthz", nginx_conf)

    def test_security_headers_and_render_blueprint(self) -> None:
        env = TestEnvironment()
        client = env.setup()
        try:
            resp = client.get("/api/health")
            self.assertEqual(resp.headers.get("x-content-type-options"), "nosniff")
            self.assertEqual(resp.headers.get("x-frame-options"), "DENY")
            self.assertEqual(resp.headers.get("referrer-policy"), "strict-origin-when-cross-origin")

            auth_resp = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
            self.assertEqual(auth_resp.headers.get("cache-control"), "no-store")
        finally:
            env.teardown()

        debug_prod = Settings(
            environment="production",
            debug=True,
            jwt_secret_key="a" * 48,
            cors_origins="https://krikbuzz.example.com",
            database_url="postgresql://user:pass@db.example.com:5432/krikbuzz",
            bootstrap_admin_password="short",
        )
        issues = debug_prod.validate_production_config()
        self.assertTrue(any("DEBUG" in i for i in issues))
        self.assertTrue(any("BOOTSTRAP_ADMIN_PASSWORD" in i for i in issues))

        render_yaml = (PROJECT_ROOT / "render.yaml").read_text(encoding="utf-8")
        self.assertIn("type: keyvalue", render_yaml)
        self.assertIn("CRICKET_DATA_PROVIDER", render_yaml)
        self.assertIn("CRICKET_API_KEY", render_yaml)
        self.assertIn("healthCheckPath: /api/health", render_yaml)


if __name__ == "__main__":
    unittest.main()
