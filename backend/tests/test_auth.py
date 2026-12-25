"""Tests for authentication, password hashing, JWT validation, and RBAC."""
from __future__ import annotations

import unittest

from app.database import SessionLocal
from app.models.user import User
from tests.helpers import TestEnvironment, auth_headers


class TestAuthAndRBAC(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TestEnvironment()
        self.client = self.env.setup()

    def tearDown(self) -> None:
        self.env.teardown()

    def test_signup_login_and_password_hashing(self) -> None:
        # Attempt role escalation on public signup — must still be 'fan'
        resp = self.client.post(
            "/api/auth/signup",
            json={"email": "Fan@Example.com", "password": "password123", "name": "CricketFan", "role": "admin"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("token", data)
        self.assertEqual(data["user"]["email"], "fan@example.com")
        self.assertEqual(data["user"]["name"], "CricketFan")
        self.assertEqual(data["user"]["role"], "fan")

        # Verify password is hashed (not plaintext)
        with SessionLocal() as db:
            u = db.query(User).filter(User.email == "fan@example.com").first()
            self.assertIsNotNone(u)
            self.assertNotEqual(u.password_hash, "password123")
            self.assertTrue(u.password_hash.startswith("$2"))

        # Duplicate email rejected
        dup = self.client.post(
            "/api/auth/signup",
            json={"email": "fan@example.com", "password": "password123", "name": "Duplicate"},
        )
        self.assertEqual(dup.status_code, 409)

        # Login succeeds
        login_ok = self.client.post(
            "/api/auth/login",
            json={"email": "fan@example.com", "password": "password123"},
        )
        self.assertEqual(login_ok.status_code, 200)
        self.assertIn("token", login_ok.json())

        # Wrong password rejected
        login_bad = self.client.post(
            "/api/auth/login",
            json={"email": "fan@example.com", "password": "wrongpassword"},
        )
        self.assertEqual(login_bad.status_code, 401)

    def test_unauthorized_and_admin_only_routes(self) -> None:
        # Protected endpoints reject unauthenticated requests
        self.assertEqual(
            self.client.post("/api/matches/demo/predictions", json={"innings": 1, "over": 1, "bucket": "6-10"}).status_code,
            401,
        )
        self.assertEqual(self.client.post("/api/matches/demo/chat", json={"text": "hello"}).status_code, 401)
        self.assertEqual(self.client.post("/api/matches/demo/ask", json={"question": "score?"}).status_code, 401)
        self.assertEqual(self.client.post("/api/matches/demo/simulate", json={"count": 1}).status_code, 401)

        # Invalid token rejected
        self.assertEqual(self.client.get("/api/auth/me", headers=auth_headers("invalid.jwt.token")).status_code, 401)

        # Fan cannot access admin simulate endpoint
        fan = self.env.signup_fan()
        self.assertEqual(
            self.client.post("/api/matches/demo/simulate", json={"count": 1}, headers=auth_headers(fan["token"])).status_code,
            403,
        )

        # Admin can access simulate endpoint
        admin = self.env.create_admin()
        sim_resp = self.client.post(
            "/api/matches/demo/simulate",
            json={"count": 1, "seed": 42},
            headers=auth_headers(admin["token"]),
        )
        self.assertEqual(sim_resp.status_code, 200)
        self.assertEqual(sim_resp.json()["simulated_count"], 1)


if __name__ == "__main__":
    unittest.main()
