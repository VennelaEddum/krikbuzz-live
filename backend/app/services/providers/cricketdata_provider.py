"""CricketData.org (CricAPI v1) adapter.

Important limitations honestly reflected in normalized output:
- Free tier is limited to 100 hits/day and can be delayed several minutes.
- Not all matches provide live ball-by-ball feeds on CricketData.org; when BBB
  is unavailable or restricted, `has_ball_by_ball=False` and `deliveries=[]`.
- Never fabricates scores, players, commentary, or deliveries.
- Never exposes `api_key` in exceptions, return payloads, or logs.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.services.cricket_engine import calc_run_rate
from app.services.providers.base import (
    CricketDataProvider,
    NormalizedDelivery,
    NormalizedMatchSnapshot,
    NormalizedMatchSummary,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderSchemaError,
    ProviderUnavailableError,
    sanitize_secret,
)

logger = logging.getLogger(__name__)
# Prevent httpx from logging full query strings containing `apikey=...`
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

DEFAULT_CRICKETDATA_BASE_URL = "https://api.cricapi.com/v1"


def _make_short_code(team_name: str, fallback: str = "TEA") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9\s]", "", (team_name or "")).strip()
    if not cleaned:
        return fallback
    parts = [p for p in cleaned.split() if p]
    if len(parts) >= 2:
        code = "".join(p[0] for p in parts[:4]).upper()
        return code[:4] if len(code) >= 2 else cleaned[:3].upper()
    return cleaned[:3].upper()


def _parse_overs_to_legal_balls(overs_value: Any) -> Tuple[int, str]:
    """Parse CricketData overs float/string (e.g., 12.3 -> 75 legal balls, '12.3')."""
    if overs_value is None or overs_value == "":
        return 0, "0.0"
    raw = str(overs_value).strip()
    try:
        if "." in raw:
            whole_s, frac_s = raw.split(".", 1)
            whole = max(0, int(whole_s or 0))
            frac = max(0, min(5, int((frac_s or "0")[0])))
        else:
            whole = max(0, int(raw))
            frac = 0
        return whole * 6 + frac, f"{whole}.{frac}"
    except ValueError:
        return 0, "0.0"


def _parse_datetime(raw: Any) -> Optional[datetime]:
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _overs_limit_for_format(match_format: str) -> int:
    fmt = (match_format or "t20").strip().lower()
    if fmt in ("odi", "list a", "lista"):
        return 50
    if fmt in ("test", "first class", "fc"):
        return 90
    if fmt in ("t10",):
        return 10
    return 20


def _infer_status(raw_match: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    """Map CricketData matchEnded/matchStarted/status text to normalized status + result."""
    status_text = str(raw_match.get("status") or "").strip()
    lower = status_text.lower()
    match_ended = bool(raw_match.get("matchEnded"))
    match_started = bool(raw_match.get("matchStarted"))

    if match_ended or any(k in lower for k in ("won by", "match tied", "no result", "abandoned", "match drawn")):
        return "completed", status_text or "Match completed"
    if match_started or any(k in lower for k in ("need ", "opt to", "trail by", "lead by", "live", "stumps", "innings break", "rain", "delay")):
        return "live", None
    if any(k in lower for k in ("not started", "starts at", "scheduled")):
        return "upcoming", None
    return ("live" if raw_match.get("score") else "upcoming"), None


def _safe_int(val: Any, default: int = 0) -> int:
    if val is None or val == "":
        return default
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    try:
        return round(float(val), 2)
    except (TypeError, ValueError):
        return default


def _normalize_delivery_type(raw_type: Any, extras: int) -> str:
    txt = str(raw_type or "").strip().lower()
    if "wide" in txt or txt == "wd":
        return "wide"
    if "no" in txt and "ball" in txt or txt == "nb":
        return "no_ball"
    if "leg" in txt and "bye" in txt or txt == "lb":
        return "leg_bye"
    if "bye" in txt or txt == "b":
        return "bye"
    if extras > 0 and not txt:
        return "wide"
    return "legal"


class CricketDataProviderAdapter(CricketDataProvider):
    """Official CricketData.org / CricAPI v1 REST adapter."""

    name = "cricketdata"
    supports_ball_by_ball = True  # Optional endpoint; gracefully degrades if plan/match lacks BBB

    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str] = None,
        is_delayed_tier: bool = True,
        try_ball_by_ball: bool = False,
        timeout_seconds: float = 10.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._base_url = (base_url or DEFAULT_CRICKETDATA_BASE_URL).strip().rstrip("/")
        self._is_delayed_tier = bool(is_delayed_tier)
        self._try_ball_by_ball = bool(try_ball_by_ball)
        self._timeout = float(timeout_seconds)
        self._transport = transport
        self._quota: Dict[str, Any] = {
            "provider": self.name,
            "configured": self.is_configured(),
            "hits_today": None,
            "hits_used": None,
            "hits_limit": None,
            "last_success_at": None,
            "last_error": None,
            "rate_limited": False,
        }

    def is_configured(self) -> bool:
        if not self._api_key:
            return False
        placeholder = self._api_key.lower()
        return not any(p in placeholder for p in ("your_api_key", "replace_with", "placeholder"))

    def get_quota_status(self) -> Dict[str, Any]:
        return {**self._quota, "configured": self.is_configured(), "is_delayed_tier": self._is_delayed_tier}

    def _update_quota(self, info: Any) -> None:
        if not isinstance(info, dict):
            return
        for key_src, key_dst in (
            ("hitsToday", "hits_today"),
            ("hitsUsed", "hits_used"),
            ("hitsLimit", "hits_limit"),
        ):
            if info.get(key_src) is not None:
                self._quota[key_dst] = info.get(key_src)
        self._quota["last_success_at"] = datetime.now(timezone.utc).isoformat()
        self._quota["last_error"] = None
        self._quota["rate_limited"] = False

    def _record_error(self, message: str, rate_limited: bool = False) -> None:
        self._quota["last_error"] = sanitize_secret(message, self._api_key)[:200]
        if rate_limited:
            self._quota["rate_limited"] = True

    async def _request_json(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.is_configured():
            msg = "CRICKET_API_KEY is not configured for CricketData.org."
            self._record_error(msg)
            raise ProviderAuthError(msg)

        url = f"{self._base_url}/{path.lstrip('/')}"
        query = dict(params or {})
        query["apikey"] = self._api_key

        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
                response = await client.get(url, params=query)
        except httpx.TimeoutException as exc:
            msg = sanitize_secret(f"CricketData.org request timed out: {exc}", self._api_key)
            self._record_error(msg)
            raise ProviderUnavailableError(msg) from exc
        except httpx.HTTPError as exc:
            msg = sanitize_secret(f"CricketData.org network error: {exc}", self._api_key)
            self._record_error(msg)
            raise ProviderUnavailableError(msg) from exc

        if response.status_code in (401, 403):
            msg = f"CricketData.org authentication failed (HTTP {response.status_code}). Check CRICKET_API_KEY."
            self._record_error(msg)
            raise ProviderAuthError(msg)
        if response.status_code == 429:
            retry_after = _safe_int(response.headers.get("Retry-After"), default=60)
            msg = "CricketData.org rate limit exceeded (HTTP 429)."
            self._record_error(msg, rate_limited=True)
            raise ProviderRateLimitError(msg, retry_after_seconds=retry_after)
        if response.status_code >= 500:
            msg = f"CricketData.org upstream server error (HTTP {response.status_code})."
            self._record_error(msg)
            raise ProviderUnavailableError(msg)
        if response.status_code >= 400:
            msg = f"CricketData.org request rejected (HTTP {response.status_code})."
            self._record_error(msg)
            raise ProviderError(msg)

        try:
            payload = response.json()
        except ValueError as exc:
            msg = "CricketData.org returned malformed JSON."
            self._record_error(msg)
            raise ProviderSchemaError(msg) from exc

        if not isinstance(payload, dict):
            msg = "CricketData.org returned unexpected JSON root type."
            self._record_error(msg)
            raise ProviderSchemaError(msg)

        status_flag = str(payload.get("status") or "").lower()
        if status_flag and status_flag != "success":
            reason = sanitize_secret(str(payload.get("reason") or payload.get("message") or "Unknown failure"), self._api_key)
            lower_reason = reason.lower()
            if any(k in lower_reason for k in ("invalid api key", "blocked", "unauthorized", "api key")):
                self._record_error(f"CricketData.org auth error: {reason}")
                raise ProviderAuthError(f"CricketData.org auth error: {reason}")
            if any(k in lower_reason for k in ("hits", "limit", "quota", "exceeded", "too many")):
                self._record_error(f"CricketData.org quota reached: {reason}", rate_limited=True)
                raise ProviderRateLimitError(f"CricketData.org quota reached: {reason}", retry_after_seconds=300)
            self._record_error(f"CricketData.org failure: {reason}")
            raise ProviderError(f"CricketData.org failure: {reason}")

        self._update_quota(payload.get("info"))
        return payload

    def _parse_summary(self, raw: Dict[str, Any]) -> Optional[NormalizedMatchSummary]:
        ext_id = str(raw.get("id") or "").strip()
        if not ext_id:
            return None

        teams = raw.get("teams") or []
        team_info = raw.get("teamInfo") or []
        team_a = str(teams[0]).strip() if len(teams) >= 1 and teams[0] else ""
        team_b = str(teams[1]).strip() if len(teams) >= 2 and teams[1] else ""
        if not team_a and len(team_info) >= 1 and isinstance(team_info[0], dict):
            team_a = str(team_info[0].get("name") or "").strip()
        if not team_b and len(team_info) >= 2 and isinstance(team_info[1], dict):
            team_b = str(team_info[1].get("name") or "").strip()
        name = str(raw.get("name") or f"{team_a or 'Team A'} vs {team_b or 'Team B'}").strip()
        if not team_a or not team_b:
            vs_parts = re.split(r"\s+vs\s+", name.split(",")[0], flags=re.IGNORECASE)
            if len(vs_parts) >= 2:
                team_a = team_a or vs_parts[0].strip()
                team_b = team_b or vs_parts[1].strip()
        team_a = team_a or "Team A"
        team_b = team_b or "Team B"

        short_a = _make_short_code(team_a, "TMA")
        short_b = _make_short_code(team_b, "TMB")
        if len(team_info) >= 1 and isinstance(team_info[0], dict) and team_info[0].get("shortname"):
            short_a = str(team_info[0]["shortname"]).strip()[:8].upper()
        if len(team_info) >= 2 and isinstance(team_info[1], dict) and team_info[1].get("shortname"):
            short_b = str(team_info[1]["shortname"]).strip()[:8].upper()

        match_format = str(raw.get("matchType") or "t20").strip().lower()
        overs_limit = _overs_limit_for_format(match_format)
        status, _result = _infer_status(raw)

        innings_summaries: List[Dict[str, Any]] = []
        raw_scores = raw.get("score") or []
        if isinstance(raw_scores, list):
            for idx, sc in enumerate(raw_scores, start=1):
                if not isinstance(sc, dict):
                    continue
                runs = _safe_int(sc.get("r"))
                wkts = _safe_int(sc.get("w"))
                legal_balls, overs_str = _parse_overs_to_legal_balls(sc.get("o"))
                inning_label = str(sc.get("inning") or f"Innings {idx}")
                innings_summaries.append(
                    {
                        "innings": idx,
                        "batting_team": inning_label,
                        "total_runs": runs,
                        "total_wickets": wkts,
                        "legal_balls": legal_balls,
                        "overs": overs_str,
                        "run_rate": calc_run_rate(runs, legal_balls),
                    }
                )

        return NormalizedMatchSummary(
            provider=self.name,
            external_match_id=ext_id,
            name=name,
            team_a=team_a,
            team_b=team_b,
            team_a_short=short_a,
            team_b_short=short_b,
            match_format=match_format,
            overs_limit=overs_limit,
            status=status,
            venue=str(raw.get("venue") or "Unknown Venue").strip()[:150],
            scheduled_start=_parse_datetime(raw.get("dateTimeGMT") or raw.get("date")),
            status_note=str(raw.get("status") or "").strip(),
            innings_summaries=innings_summaries,
            is_delayed=self._is_delayed_tier,
        )

    async def list_matches(self) -> List[NormalizedMatchSummary]:
        payload = await self._request_json("currentMatches", {"offset": 0})
        data = payload.get("data")
        if data is None:
            return []
        if not isinstance(data, list):
            raise ProviderSchemaError("CricketData.org 'currentMatches' returned non-list data.")
        results: List[NormalizedMatchSummary] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            summary = self._parse_summary(item)
            if summary:
                results.append(summary)
        return results

    def _parse_scorecard(
        self, raw_scorecard: Any, team_a: str, team_b: str
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], int, Dict[str, int], int, int]:
        """Parse CricketData 'scorecard' innings list strictly from real fields."""
        batting_card: List[Dict[str, Any]] = []
        bowling_card: List[Dict[str, Any]] = []
        extras_total = 0
        extras_breakdown = {"wides": 0, "no_balls": 0, "byes": 0, "leg_byes": 0}
        total_fours = 0
        total_sixes = 0

        if not isinstance(raw_scorecard, list) or not raw_scorecard:
            return batting_card, bowling_card, extras_total, extras_breakdown, total_fours, total_sixes

        # Focus latest innings for active batting/bowling card (no fabricated entries)
        latest = raw_scorecard[-1]
        if not isinstance(latest, dict):
            return batting_card, bowling_card, extras_total, extras_breakdown, total_fours, total_sixes

        raw_extras = latest.get("extras") or {}
        if isinstance(raw_extras, dict):
            extras_total = _safe_int(raw_extras.get("r"))
            extras_breakdown = {
                "wides": _safe_int(raw_extras.get("w")),
                "no_balls": _safe_int(raw_extras.get("nb")),
                "byes": _safe_int(raw_extras.get("b")),
                "leg_byes": _safe_int(raw_extras.get("lb")),
            }

        raw_bat = latest.get("batting") or []
        if isinstance(raw_bat, list):
            for entry in raw_bat:
                if not isinstance(entry, dict):
                    continue
                batsman_info = entry.get("batsman") if isinstance(entry.get("batsman"), dict) else {}
                name = str(batsman_info.get("name") or entry.get("batsman") or "").strip()
                if not name:
                    continue
                runs = _safe_int(entry.get("r"))
                balls = _safe_int(entry.get("b"))
                fours = _safe_int(entry.get("4s"))
                sixes = _safe_int(entry.get("6s"))
                total_fours += fours
                total_sixes += sixes
                sr = _safe_float(entry.get("sr"), default=(round((runs / balls) * 100.0, 2) if balls > 0 else 0.0))
                dismissal_text = str(entry.get("dismissal-text") or entry.get("dismissal") or "").strip()
                is_out = bool(dismissal_text) and ("not out" not in dismissal_text.lower()) and ("batting" not in dismissal_text.lower())
                batting_card.append(
                    {
                        "name": name,
                        "runs": runs,
                        "balls": balls,
                        "fours": fours,
                        "sixes": sixes,
                        "strike_rate": sr,
                        "is_out": is_out,
                        "wicket_type": dismissal_text if is_out else None,
                        "bowler": None,
                        "on_strike": False,
                        "at_crease": not is_out,
                    }
                )

        raw_bowl = latest.get("bowling") or []
        if isinstance(raw_bowl, list):
            for entry in raw_bowl:
                if not isinstance(entry, dict):
                    continue
                bowler_info = entry.get("bowler") if isinstance(entry.get("bowler"), dict) else {}
                name = str(bowler_info.get("name") or entry.get("bowler") or "").strip()
                if not name:
                    continue
                legal_balls, overs_str = _parse_overs_to_legal_balls(entry.get("o"))
                runs_c = _safe_int(entry.get("r"))
                wickets = _safe_int(entry.get("w"))
                eco = _safe_float(entry.get("eco"), default=calc_run_rate(runs_c, legal_balls))
                bowling_card.append(
                    {
                        "name": name,
                        "overs": overs_str,
                        "legal_balls": legal_balls,
                        "runs": runs_c,
                        "wickets": wickets,
                        "economy": eco,
                        "wides": _safe_int(entry.get("wd")),
                        "no_balls": _safe_int(entry.get("nb")),
                        "dots": _safe_int(entry.get("0s")),
                        "maidens": _safe_int(entry.get("m")),
                        "is_current": False,
                    }
                )

        return batting_card, bowling_card, extras_total, extras_breakdown, total_fours, total_sixes

    def _parse_bbb_deliveries(self, raw_bbb: Any, external_match_id: str) -> List[NormalizedDelivery]:
        """Parse optional CricketData ball-by-ball array strictly without fabricating missing events."""
        if not isinstance(raw_bbb, list):
            return []
        deliveries: List[NormalizedDelivery] = []
        for idx, item in enumerate(raw_bbb):
            if not isinstance(item, dict):
                continue
            inning = _safe_int(item.get("inning"), default=1)
            over_no = _safe_int(item.get("over"), default=-1)
            ball_no = _safe_int(item.get("ball"), default=-1)
            if over_no < 0 or ball_no < 0:
                continue
            runs = _safe_int(item.get("runs"))
            extras = _safe_int(item.get("extras"))
            total_runs = _safe_int(item.get("total_runs"), default=runs + extras)
            dtype = _normalize_delivery_type(item.get("type") or item.get("delivery_type"), extras)
            wicket = bool(item.get("wicket") or item.get("isWicket"))
            striker = str(item.get("batsman") or item.get("striker") or "").strip()
            bowler = str(item.get("bowler") or "").strip()
            if not striker and not bowler:
                continue
            raw_uid = item.get("id") or f"{external_match_id}:i{inning}:o{over_no}:b{ball_no}:{idx}"
            event_key = f"cd:{raw_uid}"[:120]
            deliveries.append(
                NormalizedDelivery(
                    external_event_key=event_key,
                    innings=max(1, inning),
                    over_number=over_no,
                    ball_number=ball_no,
                    runs=runs,
                    extras=extras,
                    total_runs=total_runs,
                    wicket=wicket,
                    delivery_type=dtype,
                    striker=striker,
                    non_striker=str(item.get("non_striker") or "").strip(),
                    bowler=bowler,
                    batsman_out=str(item.get("batsman_out")).strip() if item.get("batsman_out") else (striker if wicket else None),
                    wicket_type=str(item.get("wicket_type")).strip() if item.get("wicket_type") else None,
                    commentary=str(item.get("commentary") or "").strip(),
                    timestamp=_parse_datetime(item.get("timestamp")),
                )
            )
        return deliveries

    async def fetch_match_snapshot(self, external_match_id: str) -> NormalizedMatchSnapshot:
        payload = await self._request_json("match_scorecard", {"id": external_match_id})
        data = payload.get("data")
        if not isinstance(data, dict):
            raise ProviderSchemaError(f"CricketData.org returned empty or invalid scorecard for '{external_match_id}'.")

        summary = self._parse_summary(data)
        if summary is None:
            raise ProviderSchemaError(f"CricketData.org scorecard missing match id for '{external_match_id}'.")

        status, result = _infer_status(data)
        summary.status = status

        batting_card, bowling_card, extras_total, extras_breakdown, total_fours, total_sixes = self._parse_scorecard(
            data.get("scorecard"), summary.team_a, summary.team_b
        )

        # Derive authoritative headline score strictly from provider's innings summary array
        innings_summaries = summary.innings_summaries
        current_innings = len(innings_summaries) if innings_summaries else 1
        total_runs = 0
        total_wickets = 0
        legal_balls = 0
        overs_str = "0.0"
        batting_team = summary.team_a
        bowling_team = summary.team_b
        target: Optional[int] = None
        runs_needed: Optional[int] = None
        balls_remaining: Optional[int] = None
        rrr: Optional[float] = None

        if innings_summaries:
            latest_inn = innings_summaries[-1]
            total_runs = int(latest_inn["total_runs"])
            total_wickets = int(latest_inn["total_wickets"])
            legal_balls = int(latest_inn["legal_balls"])
            overs_str = str(latest_inn["overs"])
            label = str(latest_inn.get("batting_team") or "")
            if summary.team_b.lower() in label.lower():
                batting_team, bowling_team = summary.team_b, summary.team_a
            elif summary.team_a.lower() in label.lower():
                batting_team, bowling_team = summary.team_a, summary.team_b
            elif current_innings >= 2:
                batting_team, bowling_team = summary.team_b, summary.team_a

            if len(innings_summaries) >= 2 and summary.match_format != "test":
                target = int(innings_summaries[0]["total_runs"]) + 1
                runs_needed = max(0, target - total_runs)
                max_balls = summary.overs_limit * 6
                balls_remaining = max(0, max_balls - legal_balls)
                if balls_remaining > 0 and status == "live":
                    rrr = calc_run_rate(runs_needed, balls_remaining)

        crr = calc_run_rate(total_runs, legal_balls)
        completed_overs = legal_balls // 6

        active_batters = [b for b in batting_card if not b["is_out"]]
        striker = active_batters[0] if len(active_batters) >= 1 else None
        non_striker = active_batters[1] if len(active_batters) >= 2 else None
        if striker:
            striker = {**striker, "on_strike": True, "at_crease": True}
        if non_striker:
            non_striker = {**non_striker, "on_strike": False, "at_crease": True}
        current_bowler = {**bowling_card[-1], "is_current": True} if bowling_card else None

        deliveries: List[NormalizedDelivery] = []
        if self._try_ball_by_ball and status == "live":
            try:
                bbb_payload = await self._request_json("match_bbb", {"id": external_match_id})
                bbb_data = bbb_payload.get("data")
                raw_bbb = bbb_data.get("bbb") if isinstance(bbb_data, dict) else None
                deliveries = self._parse_bbb_deliveries(raw_bbb, external_match_id)
            except (ProviderRateLimitError, ProviderAuthError):
                # Do not swallow auth or quota limits silently
                raise
            except ProviderError as exc:
                logger.info(
                    "CricketData.org BBB unavailable for match=%s (%s); keeping authoritative scorecard only.",
                    external_match_id,
                    sanitize_secret(str(exc), self._api_key),
                )

        delay_note = (
            "CricketData.org free/standard feed may be delayed several minutes."
            if self._is_delayed_tier
            else None
        )

        return NormalizedMatchSnapshot(
            summary=summary,
            current_innings=current_innings,
            batting_team=batting_team,
            bowling_team=bowling_team,
            total_runs=total_runs,
            total_wickets=total_wickets,
            legal_balls=legal_balls,
            overs=overs_str,
            completed_overs=completed_overs,
            current_over_number=completed_overs + (1 if legal_balls % 6 else 0) if legal_balls else 0,
            run_rate=crr,
            target=target,
            required_run_rate=rrr,
            balls_remaining=balls_remaining,
            runs_needed=runs_needed,
            result=result,
            extras_total=extras_total,
            extras_breakdown=extras_breakdown,
            total_fours=total_fours,
            total_sixes=total_sixes,
            striker=striker,
            non_striker=non_striker,
            current_bowler=current_bowler,
            batting_card=batting_card,
            bowling_card=bowling_card,
            innings_summaries=innings_summaries,
            deliveries=deliveries,
            has_ball_by_ball=bool(deliveries),
            is_delayed=self._is_delayed_tier,
            delay_note=delay_note,
            quota_info=self.get_quota_status(),
        )
