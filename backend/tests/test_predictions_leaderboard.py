"""Tests for prediction validation, locking, scoring, and leaderboard rankings."""
from __future__ import annotations

import unittest

from tests.helpers import TestEnvironment, auth_headers


class TestPredictionsAndLeaderboard(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TestEnvironment()
        self.client = self.env.setup()

    def tearDown(self) -> None:
        self.env.teardown()

    def test_prediction_lifecycle_scoring_and_leaderboard(self) -> None:
        admin = self.env.create_admin()
        fan1 = self.env.signup_fan("f1@example.com", "pass123", "Alice")
        fan2 = self.env.signup_fan("f2@example.com", "pass123", "Bob")
        fan3 = self.env.signup_fan("f3@example.com", "pass123", "Charlie")

        # Invalid bucket rejected (422)
        bad = self.client.post(
            "/api/matches/demo/predictions",
            json={"innings": 1, "over": 0, "bucket": "99+"},
            headers=auth_headers(fan1["token"]),
        )
        self.assertEqual(bad.status_code, 422)

        # Valid predictions for innings 1, over 0
        self.assertEqual(
            self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 0, "bucket": "6-10"},
                headers=auth_headers(fan1["token"]),
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 0, "bucket": "0-5"},
                headers=auth_headers(fan2["token"]),
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 0, "bucket": "11+"},
                headers=auth_headers(fan3["token"]),
            ).status_code,
            201,
        )

        # Duplicate prediction rejected (409)
        dup = self.client.post(
            "/api/matches/demo/predictions",
            json={"innings": 1, "over": 0, "bucket": "11+"},
            headers=auth_headers(fan1["token"]),
        )
        self.assertEqual(dup.status_code, 409)

        # Bowl 1st legal ball of over 0 (1 run) -> over 0 is now STARTED & LOCKED
        self.client.post(
            "/api/matches/demo/simulate",
            json={"count": 1, "delivery_type": "legal", "runs": 1},
            headers=auth_headers(admin["token"]),
        )

        # Late user cannot predict over 0 after it started
        fan4 = self.env.signup_fan("f4@example.com", "pass123", "LateFan")
        locked = self.client.post(
            "/api/matches/demo/predictions",
            json={"innings": 1, "over": 0, "bucket": "6-10"},
            headers=auth_headers(fan4["token"]),
        )
        self.assertEqual(locked.status_code, 400)

        # Check status transitioned to 'locked'
        mine_before = self.client.get("/api/matches/demo/predictions/me", headers=auth_headers(fan1["token"])).json()
        self.assertEqual(mine_before["predictions"][0]["status"], "locked")

        # Complete over 0: bowl 5 more legal balls (1 wide + 5x 1-run -> total = 1+1+5 = 7 runs => bucket '6-10')
        self.client.post(
            "/api/matches/demo/simulate",
            json={"count": 1, "delivery_type": "wide"},
            headers=auth_headers(admin["token"]),
        )
        self.client.post(
            "/api/matches/demo/simulate",
            json={"count": 5, "delivery_type": "legal", "runs": 1},
            headers=auth_headers(admin["token"]),
        )

        # Verify scoring:
        # Actual runs = 7 (bucket '6-10') -> Alice (6-10)=10, Bob (0-5)=3 (adjacent), Charlie (11+)=3 (adjacent)
        lb = self.client.get("/api/matches/demo/leaderboard").json()["leaderboard"]
        self.assertEqual(len(lb), 3)
        self.assertEqual(lb[0]["username"], "Alice")
        self.assertEqual(lb[0]["total_points"], 10)
        self.assertEqual(lb[0]["correct_predictions"], 1)
        self.assertEqual(lb[0]["accuracy"], 100.0)
        self.assertEqual(lb[1]["total_points"], 3)
        self.assertEqual(lb[2]["total_points"], 3)

        # Now test miss (0 points): predict 11+ on over 1, bowl six dot balls (0 runs => bucket '0-5')
        self.assertEqual(
            self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 1, "bucket": "11+"},
                headers=auth_headers(fan2["token"]),
            ).status_code,
            201,
        )
        self.client.post(
            "/api/matches/demo/simulate",
            json={"count": 6, "delivery_type": "legal", "runs": 0},
            headers=auth_headers(admin["token"]),
        )
        bob_preds = self.client.get("/api/matches/demo/predictions/me", headers=auth_headers(fan2["token"])).json()["predictions"]
        ov1_pred = next(p for p in bob_preds if p["over"] == 1)
        self.assertEqual(ov1_pred["points"], 0)
        self.assertEqual(ov1_pred["actual_runs"], 0)
        self.assertEqual(ov1_pred["actual_bucket"], "0-5")


if __name__ == "__main__":
    unittest.main()
