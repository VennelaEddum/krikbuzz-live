"""AI chat moderation using Google Gemini with conservative local safety fallback."""
from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from typing import Tuple

from app.config import settings

logger = logging.getLogger(__name__)

# Conservative local blocklist for fallback when Gemini is unavailable or fails
_BLOCKED_PATTERNS = [
    re.compile(r"\b(idiot|moron|stupid|dumbass|loser|scumbag|bastard|bitch|asshole|fuck|fucking|shit|motherfucker|cunt|dick|prick|slut|whore)\b", re.I),
    re.compile(r"\b(kill\s+yourself|kys|i\s+will\s+kill\s+you|die\s+you|murder\s+you|beat\s+you\s+up|stab\s+you|shoot\s+you)\b", re.I),
    re.compile(r"\b(hate\s+all|go\s+back\s+to\s+your|subhuman|vermin|nigger|faggot|retard|chink|paki|kike)\b", re.I),
    re.compile(r"\b(cheat\s+code|buy\s+crypto|free\s+money\s+click|telegram\.me|bit\.ly/\w+)\b", re.I),
]


@dataclass
class ModerationResult:
    allowed: bool
    reason: str = ""
    provider: str = "local"


def local_moderate(text: str) -> ModerationResult:
    """Deterministic conservative moderation fallback."""
    cleaned = text.strip()
    if not cleaned:
        return ModerationResult(allowed=False, reason="Empty message.", provider="local")

    for pattern in _BLOCKED_PATTERNS:
        if pattern.search(cleaned):
            return ModerationResult(
                allowed=False,
                reason="Message flagged for abusive, hateful, threatening, or inappropriate language.",
                provider="local",
            )

    # Check extreme shouting/spam bursts of repeated symbols
    if re.search(r"(.)\1{9,}", cleaned):
        return ModerationResult(allowed=False, reason="Message flagged as spam.", provider="local")

    return ModerationResult(allowed=True, reason="ok", provider="local")


async def moderate_message(text: str) -> ModerationResult:
    """Moderate chat text via Gemini; always run local safety check as a fast guard/fallback."""
    local_check = local_moderate(text)
    if not local_check.allowed:
        return local_check

    if not settings.gemini_api_key:
        return local_check

    prompt = (
        "Classify whether the following live cricket fan chat message is safe to display. "
        "Reject messages containing abuse, profanity, harassment, hate speech, threats, violence, "
        "sexual content, or spam. Allow enthusiastic sports banter like 'What a six!' or 'Bowler looks tired'.\n"
        'Respond strictly with JSON: {"allowed": true|false, "reason": "short reason"}\n\n'
        f"Message: {json.dumps(text)}"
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

        raw = await asyncio.wait_for(asyncio.to_thread(_call), timeout=4.0)
        raw = raw.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I).strip()
        data = json.loads(raw)
        allowed = bool(data.get("allowed", False))
        reason = str(data.get("reason") or ("ok" if allowed else "Flagged by AI moderator."))
        return ModerationResult(allowed=allowed, reason=reason, provider="gemini")
    except Exception as exc:
        logger.warning("Gemini moderation unavailable (%s); using local fallback result.", exc)
        return local_check
