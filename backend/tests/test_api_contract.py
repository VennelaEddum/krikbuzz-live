"""API contract verification suite matching every required endpoint & schema."""
from __future__ import annotations

import unittest

from tests.helpers import TestEnvironment, auth_headers


class TestAPIContract(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TestEnvironment()
        self.client = self.env.setup()

    def tearDown(self) -> None:
        self.env.teardown()

    def test_exact_required_endpoints_and_shapes(self) -> None:
        # GET /api/health
        h = self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json(), {"status": "ok"})

        # POST /api/auth/signup
        s = self.client.post("/api/auth/signup", json={"email": "c@example.com", "password": "password123", "name": "ContractFan"})
        self.assertEqual(s.status_code, 200)
        self.assertEqual(set(s.json().keys()), {"token", "user"})
        self.assertEqual(set(s.json()["user"].keys()), {"id", "email", "name", "role"})
        self.assertEqual(s.json()["user"]["role"], "fan")

        # POST /api/auth/login
        l = self.client.post("/api/auth/login", json={"email": "c@example.com", "password": "password123"})
        self.assertEqual(l.status_code, 200)
        token = l.json()["token"]
        headers = auth_headers(token)

        # GET /api/matches
        ms = self.client.get("/api/matches")
        self.assertEqual(ms.status_code, 200)
        self.assertIn("matches", ms.json())
        self.assertTrue(any(m["id"] == "demo" for m in ms.json()["matches"]))

        # GET /api/matches/{id}
        md = self.client.get("/api/matches/demo")
        self.assertEqual(md.status_code, 200)
        self.assertEqual(md.json()["id"], "demo")

        # Admin simulate 3 balls
        admin = self.env.create_admin()
        sim = self.client.post("/api/matches/demo/simulate", json={"count": 3, "seed": 7}, headers=auth_headers(admin["token"]))
        self.assertEqual(sim.status_code, 200)

        # GET /api/matches/{id}/balls?since={seq}
        b = self.client.get("/api/matches/demo/balls?since=1")
        self.assertEqual(b.status_code, 200)
        self.assertIn("balls", b.json())
        seqs = [x["seq"] for x in b.json()["balls"]]
        self.assertEqual(seqs, [2, 3])

        # POST /api/matches/{id}/predictions
        p = self.client.post("/api/matches/demo/predictions", json={"innings": 1, "over": 12, "bucket": "6-10"}, headers=headers)
        self.assertEqual(p.status_code, 201)

        # GET /api/matches/{id}/leaderboard
        lb = self.client.get("/api/matches/demo/leaderboard")
        self.assertEqual(lb.status_code, 200)
        self.assertIn("leaderboard", lb.json())

        # POST /api/matches/{id}/chat
        c = self.client.post("/api/matches/demo/chat", json={"text": "Great cricket!"}, headers=headers)
        self.assertEqual(c.status_code, 201)

        # POST /api/matches/{id}/ask
        a = self.client.post("/api/matches/demo/ask", json={"question": "Who is the top scorer?"}, headers=headers)
        self.assertEqual(a.status_code, 200)
        self.assertIn("answer", a.json())


if __name__ == "__main__":
    unittest.main()
