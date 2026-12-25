"""Unit tests for the pure deterministic cricket engine."""
from __future__ import annotations

import unittest

from app.services.cricket_engine import compute_match_state


def _ball(seq, innings=1, over=0, ball=1, runs=0, extras=0, wicket=False, delivery_type="legal", wicket_type=None):
    return {
        "seq": seq,
        "match_id": "demo",
        "innings": innings,
        "over_number": over,
        "ball_number": ball,
        "runs": runs,
        "extras": extras,
        "total_runs": runs + extras,
        "wicket": wicket,
        "delivery_type": delivery_type,
        "wicket_type": wicket_type,
        "timestamp": "2026-12-25T12:00:00Z",
        "commentary": "",
    }


class TestCricketEngine(unittest.TestCase):
    def test_extras_legal_vs_illegal_and_bowler_accounting(self) -> None:
        balls = [
            _ball(1, over=0, ball=1, runs=1),                              # legal 1 -> strike swaps
            _ball(2, over=0, ball=1, runs=0, extras=1, delivery_type="wide"),     # wide (illegal)
            _ball(3, over=0, ball=1, runs=4, extras=1, delivery_type="no_ball"),  # no-ball + 4 (illegal)
            _ball(4, over=0, ball=2, runs=0, extras=2, delivery_type="bye"),      # 2 byes (legal, not bowler runs)
            _ball(5, over=0, ball=3, runs=0, extras=1, delivery_type="leg_bye"),  # 1 leg bye (legal, swaps strike)
            _ball(6, over=0, ball=4, runs=6),                              # legal 6
            _ball(7, over=0, ball=5, runs=0, wicket=True, wicket_type="caught"),  # legal W (bowler credited)
            _ball(8, over=0, ball=6, runs=0, wicket=True, wicket_type="run out"), # legal W (NOT bowler credited)
        ]
        state = compute_match_state("Mumbai Mavericks", "Bengaluru Blazers", overs_limit=20, balls=balls)

        # Total runs = 1 + 1 + 5 + 2 + 1 + 6 + 0 + 0 = 16
        self.assertEqual(state["total_runs"], 16)
        self.assertEqual(state["extras_total"], 5)
        self.assertEqual(state["extras_breakdown"], {"wides": 1, "no_balls": 1, "byes": 2, "leg_byes": 1})
        # Legal balls = 6 (wide and no_ball excluded) -> overs "1.0"
        self.assertEqual(state["legal_balls"], 6)
        self.assertEqual(state["overs"], "1.0")
        self.assertEqual(state["run_rate"], 16.0)
        # Wickets = 2 total, bowler credited only 1 (run out excluded)
        self.assertEqual(state["total_wickets"], 2)
        opening_bowler = next(b for b in state["bowling_card"] if b["name"] == "M. Siraj")
        self.assertEqual(opening_bowler["wickets"], 1)
        # Bowler runs conceded excludes byes (2) and leg byes (1) -> 16 - 3 = 13
        self.assertEqual(opening_bowler["runs"], 13)
        self.assertEqual(opening_bowler["overs"], "1.0")
        # Bowler must rotate after completed over
        self.assertNotEqual(state["current_bowler"]["name"], "M. Siraj")
        # Boundaries counted
        self.assertEqual(state["total_fours"], 1)
        self.assertEqual(state["total_sixes"], 1)

    def test_strike_rotation_odd_runs_and_over_end(self) -> None:
        # After ball 1 (1 run), I. Kishan should be on strike
        s1 = compute_match_state("Mumbai Mavericks", "Bengaluru Blazers", 20, [_ball(1, runs=1)])
        self.assertEqual(s1["striker"]["name"], "I. Kishan")
        self.assertEqual(s1["non_striker"]["name"], "R. Sharma")

        # After 6 dot balls (end of over), strike swaps so I. Kishan faces over 1
        dots = [_ball(i, over=0, ball=i, runs=0) for i in range(1, 7)]
        s2 = compute_match_state("Mumbai Mavericks", "Bengaluru Blazers", 20, dots)
        self.assertEqual(s2["striker"]["name"], "I. Kishan")
        self.assertEqual(s2["non_striker"]["name"], "R. Sharma")

    def test_innings_transition_target_and_chase_completion(self) -> None:
        # 1-over match: Team A scores 12 runs (six 2s)
        inn1 = [_ball(i, innings=1, over=0, ball=i, runs=2) for i in range(1, 7)]
        s_mid = compute_match_state("Mumbai Mavericks", "Bengaluru Blazers", overs_limit=1, balls=inn1)
        self.assertEqual(s_mid["current_innings"], 2)
        self.assertEqual(s_mid["target"], 13)
        self.assertEqual(s_mid["runs_needed"], 13)
        self.assertEqual(s_mid["balls_remaining"], 6)
        self.assertEqual(s_mid["required_run_rate"], 13.0)
        self.assertEqual(s_mid["status"], "live")

        # Team B hits 6, 6, 1 -> 13 runs, wins with 3 balls left!
        inn2 = [
            _ball(7, innings=2, over=0, ball=1, runs=6),
            _ball(8, innings=2, over=0, ball=2, runs=6),
            _ball(9, innings=2, over=0, ball=3, runs=1),
        ]
        s_done = compute_match_state("Mumbai Mavericks", "Bengaluru Blazers", overs_limit=1, balls=inn1 + inn2)
        self.assertEqual(s_done["status"], "completed")
        self.assertIn("Bengaluru Blazers won by 10 wickets", s_done["result"])


if __name__ == "__main__":
    unittest.main()
