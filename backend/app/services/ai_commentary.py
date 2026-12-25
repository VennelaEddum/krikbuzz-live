"""Async AI commentary generation using Google Gemini with deterministic template fallback.

IMPORTANT: Commentary never blocks ball persistence or live WebSocket delivery.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from app.config import settings

logger = logging.getLogger(__name__)


def template_commentary(ball: Dict[str, Any]) -> str:
    """Fast deterministic commentary strictly grounded in delivery facts."""
    bowler = ball.get("bowler") or "The bowler"
    striker = ball.get("striker") or "The batter"
    delivery_type = ball.get("delivery_type", "legal")
    runs = int(ball.get("runs", 0))
    extras = int(ball.get("extras", 0))
    wicket = bool(ball.get("wicket", False))
    wicket_type = ball.get("wicket_type") or "out"
    over_label = f"{ball.get('over', 0)}.{ball.get('ball', 0)}"

    if wicket:
        return f"WICKET at {over_label}! {bowler} removes {striker} ({wicket_type}) — huge breakthrough!"
    if delivery_type == "wide":
        if extras > 1:
            return f"Wide ball from {bowler}, drifting down leg for {extras} extras."
        return f"Wide called! {bowler} errs down the leg side, 1 extra added."
    if delivery_type == "no_ball":
        if runs == 6:
            return f"No-ball smashed for SIX by {striker} off {bowler}! Free hit coming up."
        if runs == 4:
            return f"No-ball crunched for FOUR by {striker}! {bowler} overstepped."
        return f"No-ball by {bowler}! {runs} off the bat plus 1 extra."
    if delivery_type == "bye":
        return f"{extras} bye{'s' if extras != 1 else ''} sneaked as the ball beats the keeper."
    if delivery_type == "leg_bye":
        return f"Clipped off the pads for {extras} leg bye{'s' if extras != 1 else ''}."
    if runs == 6:
        return f"SIX! {striker} launches {bowler} deep into the stands at {over_label}!"
    if runs == 4:
        return f"FOUR! Crisp stroke by {striker} off {bowler}, racing to the rope."
    if runs == 3:
        return f"Well placed by {striker}, hard running brings 3 runs."
    if runs == 2:
        return f"Guided into the gap by {striker} for a comfortable brace."
    if runs == 1:
        return f"{striker} works {bowler} into the gap for a sharp single."
    return f"Dot ball! Tight line from {bowler}, {striker} defends solidly."


async def generate_ai_commentary(ball: Dict[str, Any]) -> str:
    """Generate one short commentary line via Gemini; fall back cleanly on error or missing key."""
    if not settings.gemini_api_key:
        return template_commentary(ball)

    prompt = (
        "You are a crisp T20 cricket commentator. Write EXACTLY ONE short sentence "
        "(max 20 words) describing ONLY the delivery facts below. Do not invent any score, "
        "player, stadium detail, or event not listed.\n\n"
        f"Over.Ball: {ball.get('over')}.{ball.get('ball')}\n"
        f"Bowler: {ball.get('bowler')}\n"
        f"Batter: {ball.get('striker')}\n"
        f"Delivery type: {ball.get('delivery_type')}\n"
        f"Runs off bat: {ball.get('runs')}\n"
        f"Extras: {ball.get('extras')}\n"
        f"Wicket: {ball.get('wicket')} ({ball.get('wicket_type') or 'none'})\n"
    )

    try:
        from google import genai  # type: ignore

        def _call() -> str:
            client = genai.Client(api_key=settings.gemini_api_key)
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
            )
            return (resp.text or "").strip()

        text = await asyncio.wait_for(asyncio.to_thread(_call), timeout=4.0)
        if not text:
            return template_commentary(ball)
        # Keep to a single clean sentence line
        line = text.replace("\n", " ").strip().strip('"')
        return line[:240]
    except Exception as exc:
        logger.debug("Gemini commentary fallback triggered: %s", exc)
        return template_commentary(ball)
