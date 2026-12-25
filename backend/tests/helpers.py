"""Shared isolated test harness for Krikbuzz Live automated QA tests."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal, init_db, reconfigure_database
from app.main import app
from app.models import Ball, ChatMessage, Match, Prediction, User
from app.services.auth_service import ensure_admin_user
from app.services.ball_simulator import ball_simulator
from app.services.chat_service import chat_rate_limiter


class TestEnvironment:
    """Provides a fresh isolated SQLite DB per test case."""

    def __init__(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_krikbuzz.db"
        self.db_url = f"sqlite:///{self.db_path.as_posix()}"

    def setup(self) -> TestClient:
        settings.simulator_enabled = False
        settings.gemini_api_key = None
        settings.redis_url = None
        reconfigure_database(self.db_url)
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
        self.client = TestClient(app)
        self.client.__enter__()
        return self.client

    def teardown(self) -> None:
        if hasattr(self, "client"):
            self.client.__exit__(None, None, None)
        from app.database import engine
        engine.dispose()
        try:
            self.tmpdir.cleanup()
        except OSError:
            pass

    def signup_fan(self, email: str = "fan@example.com", password: str = "password123", name: str = "CricketFan") -> dict:
        resp = self.client.post("/api/auth/signup", json={"email": email, "password": password, "name": name})
        assert resp.status_code == 200, f"Signup failed: {resp.status_code} {resp.text}"
        return resp.json()

    def create_admin(self, email: str = "admin@krikbuzz.live", password: str = "adminpass123", name: str = "Admin") -> dict:
        with SessionLocal() as db:
            ensure_admin_user(db, email=email, password=password, name=name)
        resp = self.client.post("/api/auth/login", json={"email": email, "password": password})
        assert resp.status_code == 200, f"Admin login failed: {resp.status_code} {resp.text}"
        return resp.json()


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
