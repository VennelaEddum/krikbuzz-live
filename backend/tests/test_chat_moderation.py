"""Tests for fan chat, rate limiting, AI moderation, and mocked Gemini fallback."""
from __future__ import annotations

import unittest
from unittest.mock import AsyncMock, patch

from app.services.ai_moderation import ModerationResult
from tests.helpers import TestEnvironment, auth_headers


class TestChatAndModeration(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TestEnvironment()
        self.client = self.env.setup()

    def tearDown(self) -> None:
        self.env.teardown()

    def test_chat_moderation_and_realtime_delivery(self) -> None:
        fan = self.env.signup_fan("chatter@example.com", "pass123", "Chatter")
        headers = auth_headers(fan["token"])

        with self.client.websocket_connect("/ws?matchId=demo&since=0") as ws:
            # Safe message succeeds & broadcasts over WS
            ok = self.client.post("/api/matches/demo/chat", json={"text": "What a fantastic six!"}, headers=headers)
            self.assertEqual(ok.status_code, 201)
            msg = ws.receive_json()
            self.assertEqual(msg["type"], "chat")
            self.assertEqual(msg["text"], "What a fantastic six!")
            self.assertEqual(msg["username"], "Chatter")

            # Abusive message blocked with HTTP 422 and NEVER saved or broadcast
            bad = self.client.post("/api/matches/demo/chat", json={"text": "You are such a fucking idiot"}, headers=headers)
            self.assertEqual(bad.status_code, 422)

            # Threat blocked with HTTP 422
            threat = self.client.post("/api/matches/demo/chat", json={"text": "I will kill you after the match"}, headers=headers)
            self.assertEqual(threat.status_code, 422)

            # History contains only the approved message
            hist = self.client.get("/api/matches/demo/chat").json()["messages"]
            self.assertEqual(len(hist), 1)
            self.assertEqual(hist[0]["text"], "What a fantastic six!")

    def test_chat_rate_limit_5_per_10s(self) -> None:
        fan = self.env.signup_fan("spammer@example.com", "pass123", "FastTyper")
        headers = auth_headers(fan["token"])

        statuses = []
        for i in range(6):
            r = self.client.post("/api/matches/demo/chat", json={"text": f"Nice shot {i}!"}, headers=headers)
            statuses.append(r.status_code)
        self.assertEqual(statuses[:5], [201, 201, 201, 201, 201])
        self.assertEqual(statuses[5], 429)

    def test_mocked_gemini_moderation_block(self) -> None:
        fan = self.env.signup_fan("modtest@example.com", "pass123", "ModFan")
        with patch(
            "app.services.chat_service.moderate_message",
            new=AsyncMock(return_value=ModerationResult(allowed=False, reason="Blocked by Gemini mock", provider="gemini")),
        ):
            r = self.client.post("/api/matches/demo/chat", json={"text": "Subtly hateful message"}, headers=auth_headers(fan["token"]))
            self.assertEqual(r.status_code, 422)
            self.assertIn("Blocked by Gemini mock", r.json()["detail"])


if __name__ == "__main__":
    unittest.main()
