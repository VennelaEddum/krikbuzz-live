"""Comprehensive automated tests for all 8 Krikbuzz Live 2.0 features."""
from __future__ import annotations

import asyncio
import unittest

from app.database import SessionLocal
from app.models import Ball, Match
from app.services.analytics_service import list_match_players
from app.services.fantasy_service import award_fantasy_points_for_ball
from app.services.win_probability import calculate_win_probability
from tests.helpers import TestEnvironment, auth_headers


class TestKrikbuzzV2Features(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TestEnvironment()
        self.client = self.env.setup()

    def tearDown(self) -> None:
        self.env.teardown()

    def test_win_probability_innings_wickets_targets_and_completion(self) -> None:
        base = {"overs_limit": 20, "team_a": "Mumbai Mavericks", "team_b": "Bengaluru Blazers"}

        # Innings 1: strong start beats wicket-heavy start
        good = calculate_win_probability({**base, "current_innings": 1, "total_runs": 60, "total_wickets": 0, "legal_balls": 30, "run_rate": 12.0, "status": "live"})
        poor = calculate_win_probability({**base, "current_innings": 1, "total_runs": 20, "total_wickets": 5, "legal_balls": 30, "run_rate": 4.0, "status": "live"})
        self.assertGreater(good["team_a_prob"], poor["team_a_prob"])
        self.assertAlmostEqual(good["team_a_prob"] + good["team_b_prob"], 100.0, places=1)
        self.assertEqual(good["model_type"], "deterministic_baseline")
        self.assertGreater(good["uncertainty"], 0)

        # Innings 2: easy chase vs tough chase
        easy = calculate_win_probability({**base, "current_innings": 2, "total_runs": 100, "total_wickets": 1, "legal_balls": 60, "run_rate": 10.0, "target": 130, "required_run_rate": 3.0, "status": "live"})
        hard = calculate_win_probability({**base, "current_innings": 2, "total_runs": 50, "total_wickets": 7, "legal_balls": 90, "run_rate": 3.33, "target": 180, "required_run_rate": 26.0, "status": "live"})
        self.assertGreater(easy["team_b_prob"], 80.0)
        self.assertGreater(hard["team_a_prob"], 80.0)

        # Completed match: win and tie
        won_b = calculate_win_probability({**base, "current_innings": 2, "total_runs": 151, "total_wickets": 3, "legal_balls": 110, "target": 151, "status": "completed", "result": "Bengaluru Blazers won by 7 wickets"})
        self.assertEqual((won_b["team_a_prob"], won_b["team_b_prob"], won_b["uncertainty"]), (0.0, 100.0, 0.0))

        tied = calculate_win_probability({**base, "current_innings": 2, "total_runs": 150, "total_wickets": 10, "legal_balls": 120, "target": 151, "status": "completed", "result": "Match tied"})
        self.assertEqual((tied["team_a_prob"], tied["team_b_prob"]), (50.0, 50.0))

    def test_analytics_maidens_comparison_and_head_to_head(self) -> None:
        admin = self.env.create_admin()
        adm_h = auth_headers(admin["token"])

        # Bowl 1 maiden over (6 dot balls) then 1 big over (6, 4, 1, 4, 6, W)
        self.client.post("/api/matches/demo/simulate", json={"count": 6, "delivery_type": "legal", "runs": 0}, headers=adm_h)
        for r in (6, 4, 1, 4, 6):
            self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "runs": r}, headers=adm_h)
        self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "wicket": True}, headers=adm_h)

        # Win probability endpoint persisted snapshots
        wp = self.client.get("/api/matches/demo/win-probability").json()
        self.assertEqual(len(wp["timeline"]), 12)

        # Analytics endpoint reflects maiden & totals
        an = self.client.get("/api/matches/demo/analytics").json()
        self.assertTrue(an["is_demo_data"])
        siraj = next(b for b in an["bowling_analytics"] if b["name"] == "M. Siraj")
        self.assertEqual(siraj["maidens"], 1)
        self.assertEqual(siraj["dots"], 6)
        self.assertEqual(len(an["runs_per_over"]), 2)
        self.assertEqual(an["runs_per_over"][0]["runs"], 0)
        self.assertEqual(an["runs_per_over"][1]["runs"], 21)
        self.assertEqual(len(an["wickets_timeline"]), 1)
        self.assertGreaterEqual(len(an["partnerships"]), 1)

        # Player comparison & real head-to-head
        cmp_res = self.client.get("/api/players/compare?player1_id=r-sharma&player2_id=m-siraj&match_id=demo").json()
        self.assertTrue(cmp_res["is_demo_data"])
        self.assertTrue(cmp_res["head_to_head"]["available"])
        self.assertGreater(cmp_res["head_to_head"]["encounters"][0]["balls"], 0)

        # Unknown player returns 404
        self.assertEqual(self.client.get("/api/players/compare?player1_id=nobody&player2_id=m-siraj&match_id=demo").status_code, 404)

    def test_fantasy_validation_scoring_dedup_and_lock(self) -> None:
        admin = self.env.create_admin()
        fan = self.env.signup_fan("fant@example.com", "pass123", "FantasyFan")
        fh = auth_headers(fan["token"])
        adm_h = auth_headers(admin["token"])

        players = [p["name"] for p in self.client.get("/api/matches/demo/players").json()["players"]]
        xi = players[:11]

        # Ensure invalid selections fail
        self.assertEqual(
            self.client.post("/api/matches/demo/fantasy-teams", json={"team_name": "Bad", "players": xi[:5], "captain_name": xi[0], "vice_captain_name": xi[1]}, headers=fh).status_code,
            422,
        )
        self.assertEqual(
            self.client.post("/api/matches/demo/fantasy-teams", json={"team_name": "Dup", "players": xi[:10] + [xi[0]], "captain_name": xi[0], "vice_captain_name": xi[1]}, headers=fh).status_code,
            422,
        )
        self.assertEqual(
            self.client.post("/api/matches/demo/fantasy-teams", json={"team_name": "SameC", "players": xi, "captain_name": xi[0], "vice_captain_name": xi[0]}, headers=fh).status_code,
            422,
        )

        # Valid XI with R. Sharma as Captain (2x) and I. Kishan as VC (1.5x)
        ok = self.client.post(
            "/api/matches/demo/fantasy-teams",
            json={"team_name": "Mavericks XI", "players": xi, "captain_name": "R. Sharma", "vice_captain_name": "I. Kishan"},
            headers=fh,
        )
        self.assertEqual(ok.status_code, 201)
        self.assertTrue(ok.json()["team"]["is_demo_scoring"])

        # Bowl a SIX by R. Sharma -> base = 6 runs + 2 six bonus = 8 -> Captain 2x = 16.0 pts!
        self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "runs": 6}, headers=adm_h)
        my_team = self.client.get("/api/matches/demo/fantasy/my-team", headers=fh).json()["team"]
        self.assertEqual(my_team["total_points"], 16.0)

        # Reprocessing the exact same ball MUST NOT duplicate points!
        with SessionLocal() as db:
            m = db.query(Match).filter(Match.id == "demo").first()
            b = db.query(Ball).filter(Ball.match_id == "demo", Ball.seq == 1).first()
            res = award_fantasy_points_for_ball(db, m, b)
            self.assertEqual(res["events_awarded"], 0)
        my_team_after = self.client.get("/api/matches/demo/fantasy/my-team", headers=fh).json()["team"]
        self.assertEqual(my_team_after["total_points"], 16.0)

        # Leaderboard reflects fantasy team
        flb = self.client.get("/api/matches/demo/fantasy-leaderboard").json()["leaderboard"]
        self.assertEqual(len(flb), 1)
        self.assertEqual(flb[0]["total_points"], 16.0)

        # Advance past over 5 (30 legal balls total -> already bowled 1, bowl 29 more) -> lock activates!
        self.client.post("/api/matches/demo/simulate", json={"count": 29, "delivery_type": "legal", "runs": 0}, headers=adm_h)
        locked = self.client.post(
            "/api/matches/demo/fantasy-teams",
            json={"team_name": "Late Edit", "players": xi, "captain_name": "R. Sharma", "vice_captain_name": "I. Kishan"},
            headers=fh,
        )
        self.assertEqual(locked.status_code, 400)

    def test_notifications_dedup_read_and_preferences(self) -> None:
        admin = self.env.create_admin()
        fan = self.env.signup_fan("notif@example.com", "pass123", "NotifFan")
        fh = auth_headers(fan["token"])
        adm_h = auth_headers(admin["token"])

        self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "runs": 6}, headers=adm_h)
        self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "wicket": True}, headers=adm_h)

        n1 = self.client.get("/api/notifications?match_id=demo", headers=fh).json()
        self.assertEqual(n1["total"], 2)
        self.assertEqual(n1["unread_count"], 2)

        # Mark one notification read
        nid = n1["notifications"][0]["id"]
        self.assertEqual(self.client.patch(f"/api/notifications/{nid}/read", headers=fh).status_code, 200)
        n2 = self.client.get("/api/notifications?match_id=demo", headers=fh).json()
        self.assertEqual(n2["unread_count"], 1)

        # Disable boundaries preference -> filters out the SIX alert
        self.client.put("/api/notifications/preferences", json={"boundaries": False}, headers=fh)
        n3 = self.client.get("/api/notifications?match_id=demo", headers=fh).json()
        self.assertEqual(n3["total"], 1)
        self.assertEqual(n3["notifications"][0]["category"], "wicket")

    def test_telugu_voice_ask_summaries_and_polls(self) -> None:
        admin = self.env.create_admin()
        fan = self.env.signup_fan("poll@example.com", "pass123", "PollFan")
        fh = auth_headers(fan["token"])
        adm_h = auth_headers(admin["token"])

        self.client.post("/api/matches/demo/simulate", json={"count": 6, "delivery_type": "legal", "runs": 2}, headers=adm_h)

        # Telugu win probability question auto-detected & grounded
        te_resp = self.client.post(
            "/api/matches/demo/ask",
            json={"question": "ఈ మ్యాచ్లో ఎవరు గెలిచే అవకాశం ఎక్కువ?", "language": "te"},
            headers=fh,
        ).json()
        self.assertEqual(te_resp["language"], "te")
        self.assertTrue(te_resp["grounded"])
        self.assertIn("%", te_resp["answer"])

        # Summary generation & DB caching (idempotent)
        s1 = self.client.post(
            "/api/matches/demo/summaries/generate",
            json={"summary_type": "innings", "innings": 1, "over_number": -1},
            headers=fh,
        ).json()["summary"]
        s2 = self.client.post(
            "/api/matches/demo/summaries/generate",
            json={"summary_type": "innings", "innings": 1, "over_number": -1},
            headers=fh,
        ).json()["summary"]
        self.assertEqual(s1["id"], s2["id"])
        self.assertFalse(s1["is_ai_generated"])  # fallback used when no GEMINI_API_KEY

        # Polls: default polls seeded, fan cannot create, single vote enforced
        polls = self.client.get("/api/matches/demo/polls").json()["polls"]
        self.assertEqual(len(polls), 4)

        self.assertEqual(
            self.client.post("/api/matches/demo/polls", json={"question": "Fan hack?", "options": ["A", "B"]}, headers=fh).status_code,
            403,
        )

        target_poll = polls[0]
        opt_id = target_poll["options"][0]["id"]
        v1 = self.client.post(f"/api/polls/{target_poll['id']}/vote", json={"option_id": opt_id}, headers=fh)
        self.assertEqual(v1.status_code, 200)
        self.assertEqual(v1.json()["poll"]["total_votes"], 1)

        # Duplicate vote rejected (409)
        v2 = self.client.post(f"/api/polls/{target_poll['id']}/vote", json={"option_id": opt_id}, headers=fh)
        self.assertEqual(v2.status_code, 409)

        # Admin closes poll -> further votes rejected (400)
        c = self.client.patch(f"/api/polls/{target_poll['id']}/close", headers=adm_h)
        self.assertEqual(c.status_code, 200)
        self.assertEqual(c.json()["poll"]["status"], "closed")
        fan2 = self.env.signup_fan("poll2@example.com", "pass123", "PollFan2")
        self.assertEqual(
            self.client.post(f"/api/polls/{target_poll['id']}/vote", json={"option_id": opt_id}, headers=auth_headers(fan2["token"])).status_code,
            400,
        )


if __name__ == "__main__":
    unittest.main()
