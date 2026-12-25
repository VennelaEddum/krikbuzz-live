"""Tests for AI commentary fallback, grounded Q&A, hallucination guard, and failure handling."""
from __future__ import annotations

import asyncio
import unittest
from unittest.mock import MagicMock, patch

from app.config import settings
from app.services.ai_assistant import answer_match_question, validate_numeric_claims
from app.services.ai_commentary import generate_ai_commentary, template_commentary
from tests.helpers import TestEnvironment, auth_headers


class TestAIServices(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TestEnvironment()
        self.client = self.env.setup()

    def tearDown(self) -> None:
        settings.gemini_api_key = None
        self.env.teardown()

    def test_commentary_template_fallback(self) -> None:
        line_four = template_commentary({"over": 12, "ball": 3, "bowler": "M. Siraj", "striker": "R. Sharma", "delivery_type": "legal", "runs": 4, "extras": 0, "wicket": False})
        self.assertIn("FOUR", line_four)
        line_wicket = template_commentary({"over": 12, "ball": 4, "bowler": "M. Siraj", "striker": "R. Sharma", "delivery_type": "legal", "runs": 0, "extras": 0, "wicket": True, "wicket_type": "bowled"})
        self.assertIn("WICKET", line_wicket)

        # Missing key falls back cleanly
        settings.gemini_api_key = None
        res = asyncio.run(generate_ai_commentary({"over": 0, "ball": 1, "bowler": "M. Siraj", "striker": "R. Sharma", "delivery_type": "legal", "runs": 6, "extras": 0, "wicket": False}))
        self.assertIn("SIX", res)

    def test_grounded_match_answers_and_refusal(self) -> None:
        admin = self.env.create_admin()
        fan = self.env.signup_fan("ai@example.com", "pass123", "AIFan")
        headers = auth_headers(fan["token"])

        # Simulate controlled deliveries: 6, 4, 1, Wicket
        self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "runs": 6}, headers=auth_headers(admin["token"]))
        self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "runs": 4}, headers=auth_headers(admin["token"]))
        self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "runs": 1}, headers=auth_headers(admin["token"]))
        self.client.post("/api/matches/demo/simulate", json={"count": 1, "delivery_type": "legal", "wicket": True}, headers=auth_headers(admin["token"]))

        # Total = 11/1 in 0.4 overs (1 six, 1 four)
        a_top = self.client.post("/api/matches/demo/ask", json={"question": "Who is the top scorer?"}, headers=headers).json()["answer"]
        self.assertIn("R. Sharma", a_top)
        self.assertIn("11", a_top)

        a_sixes = self.client.post("/api/matches/demo/ask", json={"question": "How many sixes have been hit?"}, headers=headers).json()["answer"]
        self.assertIn("1", a_sixes)

        a_team = self.client.post("/api/matches/demo/ask", json={"question": "How many runs has Team A scored?"}, headers=headers).json()["answer"]
        self.assertIn("11/1", a_team)

        a_wkts = self.client.post("/api/matches/demo/ask", json={"question": "Who has taken the most wickets?"}, headers=headers).json()["answer"]
        self.assertIn("wicket", a_wkts.lower())

        a_crr = self.client.post("/api/matches/demo/ask", json={"question": "What is the current run rate?"}, headers=headers).json()["answer"]
        self.assertIn("16.5", a_crr)

        a_last = self.client.post("/api/matches/demo/ask", json={"question": "What happened in the last over?"}, headers=headers).json()["answer"]
        self.assertIn("11", a_last)

        a_bat = self.client.post("/api/matches/demo/ask", json={"question": "Who is batting currently?"}, headers=headers).json()["answer"]
        # Ball 3 (1 run) rotated strike to I. Kishan, Ball 4 (W) dismissed I. Kishan -> S. Yadav replaced him!
        self.assertIn("S. Yadav", a_bat)
        self.assertIn("R. Sharma", a_bat)

        # Unavailable info MUST be refused honestly
        a_weather = self.client.post("/api/matches/demo/ask", json={"question": "What is the weather forecast at the stadium?"}, headers=headers).json()["answer"]
        self.assertIn("does not contain", a_weather.lower())

        a_salary = self.client.post("/api/matches/demo/ask", json={"question": "What is the salary of R. Sharma?"}, headers=headers).json()["answer"]
        self.assertIn("does not contain", a_salary.lower())

    def test_numeric_hallucination_guard_and_provider_failure(self) -> None:
        facts = {"total_runs": 42, "total_wickets": 2, "overs": "5.0", "run_rate": 8.4}
        self.assertTrue(validate_numeric_claims("Score is 42/2 in 5.0 overs at 8.4.", facts))
        self.assertFalse(validate_numeric_claims("Score is 999/2 in 5.0 overs.", facts))

        # Mock Gemini returning a hallucinated number -> fallback safely used
        settings.gemini_api_key = "fake-test-key"
        fake_state = {
            "id": "demo", "team_a": "Mumbai Mavericks", "team_b": "Bengaluru Blazers",
            "venue": "Arena", "status": "live", "overs_limit": 20, "current_innings": 1,
            "batting_team": "Mumbai Mavericks", "bowling_team": "Bengaluru Blazers",
            "total_runs": 10, "total_wickets": 0, "overs": "1.0", "run_rate": 10.0,
            "target": None, "required_run_rate": None, "result": None, "latest_seq": 6,
            "innings_summaries": [{"innings": 1, "batting_team": "Mumbai Mavericks", "total_runs": 10, "total_wickets": 0, "overs": "1.0", "run_rate": 10.0, "total_fours": 1, "total_sixes": 0, "extras_total": 0, "completed": False}],
            "striker": {"name": "R. Sharma", "runs": 10, "balls": 6},
            "non_striker": {"name": "I. Kishan", "runs": 0, "balls": 0},
            "current_bowler": {"name": "M. Siraj", "wickets": 0, "runs": 10, "overs": "1.0", "economy": 10.0},
            "_all_batters": [{"name": "R. Sharma", "team": "Mumbai Mavericks", "runs": 10, "balls": 6, "fours": 1, "sixes": 0, "strike_rate": 166.67}],
            "_all_bowlers": [{"name": "M. Siraj", "team": "Bengaluru Blazers", "wickets": 0, "runs": 10, "overs": "1.0", "economy": 10.0}],
            "last_over_summary": None,
        }
        import sys
        import types

        mock_resp = MagicMock()
        mock_resp.text = "R. Sharma has scored 777 runs!"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp

        fake_genai = types.ModuleType("google.genai")
        fake_genai.Client = MagicMock(return_value=mock_client)
        fake_google = types.ModuleType("google")
        fake_google.genai = fake_genai

        with patch.dict(sys.modules, {"google": fake_google, "google.genai": fake_genai}):
            out = asyncio.run(answer_match_question("Who is the top scorer?", fake_state))
            self.assertEqual(out["source"], "database_verified_fallback")
            self.assertNotIn("777", out["answer"])
            self.assertIn("10", out["answer"])

        # Mock Gemini throwing an exception -> graceful fallback
        fake_genai_err = types.ModuleType("google.genai")
        fake_genai_err.Client = MagicMock(side_effect=RuntimeError("API down"))
        fake_google_err = types.ModuleType("google")
        fake_google_err.genai = fake_genai_err

        with patch.dict(sys.modules, {"google": fake_google_err, "google.genai": fake_genai_err}):
            out_err = asyncio.run(answer_match_question("Who is the top scorer?", fake_state))
            self.assertEqual(out_err["source"], "database_fallback")
            self.assertIn("R. Sharma", out_err["answer"])


if __name__ == "__main__":
    unittest.main()
