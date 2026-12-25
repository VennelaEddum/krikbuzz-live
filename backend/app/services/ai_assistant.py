"""Retrieval-grounded 'Ask the Match' AI assistant.

Workflow:
1. Build a structured facts dictionary purely from DB-backed match state.
2. Detect out-of-scope questions asking for information absent from match data.
3. Query Gemini with ONLY the retrieved facts (if key configured).
4. Validate numeric claims in Gemini output against numbers in facts.
5. Return honest uncertainty or deterministic facts-only fallback when needed.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Dict, List, Set, Tuple

from app.config import settings
from app.services.win_probability import calculate_win_probability

logger = logging.getLogger(__name__)

# Out-of-scope topics that match data never contains
_UNAVAILABLE_TOPIC_PATTERNS = [
    re.compile(r"\b(weather|rain|temperature|humidity|wind|forecast)\b", re.I),
    re.compile(r"\b(salary|contract|net worth|price|auction|fee|money|wage|ticket)\b", re.I),
    re.compile(r"\b(crowd|attendance|capacity|seats|parking)\b", re.I),
    re.compile(r"\b(umpire|referee|commentator|coach|owner|sponsor|broadcaster)\b", re.I),
    re.compile(r"\b(toss|won the toss|elected to)\b", re.I),
    re.compile(r"\b(world cup|ipl history|last year|career|all[- ]time|head to head|next match|tomorrow)\b", re.I),
    re.compile(r"\b(wife|age|birthday|height|born|married|injury history)\b", re.I),
]

_TELUGU_CHAR_RE = re.compile(r"[\u0C00-\u0C7F]")


def detect_language(question: str, requested: str = "en") -> str:
    if requested and requested.lower().startswith("te"):
        return "te"
    if _TELUGU_CHAR_RE.search(question):
        return "te"
    return "en"


def build_match_facts(state: Dict[str, Any]) -> Dict[str, Any]:
    """Extract structured facts directly from authoritative DB-derived match state."""
    all_batters = state.get("_all_batters", [])
    all_bowlers = state.get("_all_bowlers", [])

    top_scorer = max(all_batters, key=lambda b: (b.get("runs", 0), -b.get("balls", 0)), default=None)
    top_wicket_taker = max(all_bowlers, key=lambda b: (b.get("wickets", 0), -b.get("runs", 0)), default=None)

    inn_summaries = state.get("innings_summaries", [])
    total_sixes_match = sum(i.get("total_sixes", 0) for i in inn_summaries)
    total_fours_match = sum(i.get("total_fours", 0) for i in inn_summaries)
    total_extras_match = sum(i.get("extras_total", 0) for i in inn_summaries)
    total_wickets_match = sum(i.get("total_wickets", 0) for i in inn_summaries)

    team_scores = {
        i["batting_team"]: {
            "innings": i["innings"],
            "runs": i["total_runs"],
            "wickets": i["total_wickets"],
            "overs": i["overs"],
            "run_rate": i["run_rate"],
            "fours": i["total_fours"],
            "sixes": i["total_sixes"],
            "extras": i["extras_total"],
            "completed": i["completed"],
        }
        for i in inn_summaries
    }

    last_over = state.get("last_over_summary")
    last_over_fact = None
    if last_over:
        last_over_fact = {
            "innings": last_over["innings"],
            "over": last_over["over"],
            "runs": last_over["runs"],
            "wickets": last_over["wickets"],
            "fours": last_over["fours"],
            "sixes": last_over["sixes"],
            "completed": last_over["completed"],
            "events": [
                f"{b['over']}.{b['ball']}: "
                + (
                    f"WICKET ({b.get('wicket_type') or 'out'})"
                    if b.get("wicket")
                    else (
                        f"{b['delivery_type']} (+{b['total_runs']})"
                        if b.get("delivery_type") != "legal"
                        else f"{b['runs']} run{'s' if b['runs'] != 1 else ''}"
                    )
                )
                for b in last_over.get("balls", [])
            ],
        }

    return {
        "match_id": state["id"],
        "team_a": state["team_a"],
        "team_b": state["team_b"],
        "venue": state["venue"],
        "status": state["status"],
        "overs_limit": state["overs_limit"],
        "current_innings": state["current_innings"],
        "batting_team": state["batting_team"],
        "bowling_team": state["bowling_team"],
        "current_score": f"{state['total_runs']}/{state['total_wickets']}",
        "total_runs": state["total_runs"],
        "total_wickets": state["total_wickets"],
        "overs": state["overs"],
        "run_rate": state["run_rate"],
        "target": state["target"],
        "required_run_rate": state["required_run_rate"],
        "result": state["result"],
        "total_sixes_match": total_sixes_match,
        "total_fours_match": total_fours_match,
        "total_extras_match": total_extras_match,
        "total_wickets_match": total_wickets_match,
        "team_scores": team_scores,
        "striker": state.get("striker"),
        "non_striker": state.get("non_striker"),
        "current_bowler": state.get("current_bowler"),
        "top_scorer": top_scorer,
        "top_wicket_taker": top_wicket_taker,
        "last_over": last_over_fact,
        "batters": all_batters,
        "bowlers": all_bowlers,
        "latest_seq": state.get("latest_seq", 0),
    }


def _is_unavailable_question(question: str) -> bool:
    return any(p.search(question) for p in _UNAVAILABLE_TOPIC_PATTERNS)


def _extract_numbers_from_obj(obj: Any) -> Set[str]:
    nums: Set[str] = set()
    raw = json.dumps(obj)
    for token in re.findall(r"\d+(?:\.\d+)?", raw):
        nums.add(token)
        if "." in token:
            nums.add(token.split(".")[0])
    # Allow trivial structural numbers 0, 1, 2
    nums.update({"0", "1", "2"})
    return nums


def validate_numeric_claims(answer: str, facts: Dict[str, Any]) -> bool:
    """Verify every number emitted by Gemini appears in the retrieved facts."""
    allowed = _extract_numbers_from_obj(facts)
    found = re.findall(r"\d+(?:\.\d+)?", answer)
    for num in found:
        if num in allowed:
            continue
        # Handle trailing zeros like 8.50 vs 8.5
        try:
            f_val = float(num)
            if any(abs(float(a) - f_val) < 1e-6 for a in allowed):
                continue
        except ValueError:
            pass
        logger.warning("Rejecting ungrounded numeric claim '%s' in AI answer.", num)
        return False
    return True


def deterministic_answer(question: str, facts: Dict[str, Any]) -> Tuple[str, List[str]]:
    """Produce a crisp, 100% grounded answer directly from structured facts."""
    q = question.strip().lower()

    if _is_unavailable_question(q):
        return (
            "The match data does not contain that information. I can answer questions about "
            "live scores, batters, bowlers, run rate, boundaries, wickets, and the last over.",
            ["scope_check"],
        )

    if facts["latest_seq"] == 0:
        return (
            f"{facts['team_a']} vs {facts['team_b']} at {facts['venue']} has not recorded any deliveries yet.",
            ["status", "latest_seq"],
        )

    if any(k in q for k in ("top scorer", "highest scorer", "most runs", "leading run", "best batter", "best batsman")):
        top = facts.get("top_scorer")
        if top and top.get("balls", 0) > 0:
            return (
                f"{top['name']} ({top['team']}) is the top scorer with {top['runs']} runs off "
                f"{top['balls']} balls ({top['fours']} fours, {top['sixes']} sixes, SR {top['strike_rate']}).",
                ["top_scorer"],
            )
        return ("No batters have faced a delivery yet in the stored match data.", ["top_scorer"])

    if any(k in q for k in ("most wickets", "top wicket", "highest wicket", "best bowler", "leading wicket")):
        bw = facts.get("top_wicket_taker")
        if bw and bw.get("wickets", 0) > 0:
            return (
                f"{bw['name']} ({bw['team']}) has taken the most wickets with {bw['wickets']} "
                f"wicket{'s' if bw['wickets'] != 1 else ''} for {bw['runs']} runs in {bw['overs']} overs (econ {bw['economy']}).",
                ["top_wicket_taker"],
            )
        return ("No wickets have fallen yet in the current match data.", ["top_wicket_taker"])

    if any(k in q for k in ("who is batting", "current batter", "current batsman", "at the crease", "striker")):
        s = facts.get("striker")
        ns = facts.get("non_striker")
        cb = facts.get("current_bowler")
        parts = []
        if s:
            parts.append(f"{s['name']}* ({s['runs']} off {s['balls']})")
        if ns:
            parts.append(f"{ns['name']} ({ns['runs']} off {ns['balls']})")
        msg = f"Currently batting for {facts['batting_team']}: " + " and ".join(parts) + "."
        if cb:
            msg += f" {cb['name']} is bowling ({cb['wickets']}/{cb['runs']} in {cb['overs']} overs)."
        return (msg, ["striker", "non_striker", "current_bowler"])

    if any(k in q for k in ("who is bowling", "current bowler")):
        cb = facts.get("current_bowler")
        if cb:
            return (
                f"{cb['name']} is currently bowling for {facts['bowling_team']}: "
                f"{cb['wickets']} wicket{'s' if cb['wickets'] != 1 else ''} for {cb['runs']} runs "
                f"in {cb['overs']} overs (economy {cb['economy']}).",
                ["current_bowler"],
            )

    if any(k in q for k in ("last over", "previous over", "recent over", "what happened")):
        lo = facts.get("last_over")
        if lo:
            events_str = ", ".join(lo["events"])
            status_lbl = "completed" if lo["completed"] else "in progress"
            return (
                f"Over {lo['over']} (innings {lo['innings']}, {status_lbl}): "
                f"{lo['runs']} run{'s' if lo['runs'] != 1 else ''} and {lo['wickets']} "
                f"wicket{'s' if lo['wickets'] != 1 else ''}. Balls: {events_str}.",
                ["last_over"],
            )
        return ("No over data is available yet.", ["last_over"])

    if "required run rate" in q or "rrr" in q or "target" in q:
        if facts.get("target") is not None:
            return (
                f"Target is {facts['target']}. {facts['batting_team']} are {facts['current_score']} "
                f"in {facts['overs']} overs with a required run rate of {facts['required_run_rate']}.",
                ["target", "required_run_rate", "current_score"],
            )
        return ("No target has been set yet — the first innings is still in progress.", ["target"])

    if "run rate" in q or "crr" in q:
        return (
            f"The current run rate for {facts['batting_team']} is {facts['run_rate']} "
            f"({facts['current_score']} in {facts['overs']} overs).",
            ["run_rate", "current_score", "overs"],
        )

    if "six" in q:
        return (
            f"There have been {facts['total_sixes_match']} six{'es' if facts['total_sixes_match'] != 1 else ''} "
            f"hit in the match so far.",
            ["total_sixes_match"],
        )

    if "four" in q:
        return (
            f"There have been {facts['total_fours_match']} four{'s' if facts['total_fours_match'] != 1 else ''} "
            f"hit in the match so far.",
            ["total_fours_match"],
        )

    if "extra" in q:
        return (
            f"There have been {facts['total_extras_match']} extra run{'s' if facts['total_extras_match'] != 1 else ''} "
            f"conceded in the match so far.",
            ["total_extras_match"],
        )

    if "wicket" in q:
        return (
            f"{facts['batting_team']} have lost {facts['total_wickets']} wicket{'s' if facts['total_wickets'] != 1 else ''} "
            f"in the current innings ({facts['total_wickets_match']} total wickets across the match).",
            ["total_wickets", "total_wickets_match"],
        )

    if "venue" in q or "where" in q or "stadium" in q:
        return (f"This match is being played at {facts['venue']}.", ["venue"])

    # Check team-specific run queries ("team a", "mumbai", "team b", "bengaluru")
    team_a_l = facts["team_a"].lower()
    team_b_l = facts["team_b"].lower()
    if "team a" in q or any(tok in q for tok in team_a_l.split()):
        ts = facts["team_scores"].get(facts["team_a"])
        if ts:
            return (
                f"{facts['team_a']} scored {ts['runs']}/{ts['wickets']} in {ts['overs']} overs (run rate {ts['run_rate']}).",
                ["team_scores"],
            )
    if "team b" in q or any(tok in q for tok in team_b_l.split()):
        ts = facts["team_scores"].get(facts["team_b"])
        if ts:
            return (
                f"{facts['team_b']} scored {ts['runs']}/{ts['wickets']} in {ts['overs']} overs (run rate {ts['run_rate']}).",
                ["team_scores"],
            )
        return (
            f"{facts['team_b']} have not batted yet. {facts['team_a']} are {facts['current_score']} in {facts['overs']} overs.",
            ["team_scores", "current_score"],
        )

    if any(k in q for k in ("score", "runs", "how many", "status", "summary")):
        s_msg = f"{facts['batting_team']} are {facts['current_score']} in {facts['overs']} overs (RR {facts['run_rate']})."
        if facts.get("target") is not None:
            s_msg += f" Target: {facts['target']} (RRR {facts['required_run_rate']})."
        if facts.get("result"):
            s_msg += f" Result: {facts['result']}."
        return (s_msg, ["current_score", "overs", "run_rate", "target"])

    return (
        "The stored match data does not directly answer that question. "
        f"Currently {facts['batting_team']} are {facts['current_score']} in {facts['overs']} overs against "
        f"{facts['bowling_team']} at {facts['venue']}. Try asking about the top scorer, wickets, run rate, sixes, or last over.",
        ["scope_fallback"],
    )


def _telugu_answer(question: str, facts: Dict[str, Any], wp: Dict[str, Any]) -> Tuple[str, List[str]]:
    """Grounded Telugu responder using live match facts & deterministic win probability."""
    q = question.strip().lower()
    if _is_unavailable_question(q):
        return (
            "ఈ సమాచారం ప్రస్తుత మ్యాచ్ డేటాలో లేదు. స్కోర్, బ్యాటర్లు, బౌలర్లు, రన్ రేట్, వికెట్లు మరియు గెలుపు అవకాశాల గురించి అడగండి.",
            ["scope_check"],
        )
    if any(k in q for k in ("గెలిచే", "గెలుపు", "ఎవరు గెలు", "win", "chance", "probability")):
        leader = facts["team_a"] if wp["team_a_prob"] >= wp["team_b_prob"] else facts["team_b"]
        leader_p = max(wp["team_a_prob"], wp["team_b_prob"])
        return (
            f"ప్రస్తుత స్కోర్ {facts['batting_team']} {facts['current_score']} ({facts['overs']} ఓవర్లు) ప్రకారం, "
            f"{leader} గెలిచే అవకాశం ఎక్కువ ({leader_p}%). ({facts['team_a']}: {wp['team_a_prob']}%, {facts['team_b']}: {wp['team_b_prob']}%).",
            ["win_probability"],
        )
    if any(k in q for k in ("బ్యాటింగ్", "క్రీజు", "batting", "striker")):
        s = facts.get("striker")
        ns = facts.get("non_striker")
        if s and ns:
            return (
                f"ప్రస్తుతం {facts['batting_team']} తరఫున {s['name']} ({s['runs']} పరుగులు, {s['balls']} బంతులు) "
                f"మరియు {ns['name']} ({ns['runs']} పరుగులు, {ns['balls']} బంతులు) బ్యాటింగ్ చేస్తున్నారు.",
                ["striker", "non_striker"],
            )
    if any(k in q for k in ("వికెట్లు", "వికెట్", "wickets")):
        bw = facts.get("top_wicket_taker")
        if bw and bw.get("wickets", 0) > 0:
            return (
                f"అత్యధిక వికెట్లు తీసిన బౌలర్ {bw['name']} ({bw['wickets']} వికెట్లు, {bw['runs']} పరుగులు).",
                ["top_wicket_taker"],
            )
        return ("ఈ మ్యాచ్‌లో ఇంకా వికెట్లు పడలేదు.", ["top_wicket_taker"])
    if any(k in q for k in ("కావాలి", "లక్ష్యం", "target", "required")):
        if facts.get("target") is not None:
            needed = max(0, int(facts["target"]) - int(facts["total_runs"]))
            return (
                f"లక్ష్యం {facts['target']}. {facts['batting_team']} గెలవడానికి ఇంకా {needed} పరుగులు కావాలి (RRR {facts['required_run_rate']}).",
                ["target", "required_run_rate"],
            )
        return ("ఇంకా మొదటి ఇన్నింగ్స్ జరుగుతోంది, లక్ష్యం నిర్ధారించబడలేదు.", ["target"])
    if any(k in q for k in ("రన్ రేట్", "run rate", "crr")):
        return (
            f"ప్రస్తుత రన్ రేట్ {facts['run_rate']} ({facts['batting_team']} {facts['current_score']} / {facts['overs']} ఓవర్లు).",
            ["run_rate"],
        )
    return (
        f"ప్రస్తుతం {facts['batting_team']} {facts['current_score']} ({facts['overs']} ఓవర్లు, రన్ రేట్ {facts['run_rate']}). "
        f"{facts['team_a']}: {wp['team_a_prob']}%, {facts['team_b']}: {wp['team_b_prob']}%.",
        ["current_score", "win_probability"],
    )


async def answer_match_question(question: str, state: Dict[str, Any], language: str = "en") -> Dict[str, Any]:
    """Answer a fan's question using retrieved database facts + deterministic win prob + optional Gemini."""
    facts = build_match_facts(state)
    wp = calculate_win_probability(state)
    facts["win_probability"] = {
        "team_a_prob": wp["team_a_prob"],
        "team_b_prob": wp["team_b_prob"],
        "explanation": wp["explanation"],
        "model_type": wp["model_type"],
    }
    lang = detect_language(question, language)

    if _is_unavailable_question(question):
        ans, used = (_telugu_answer(question, facts, wp) if lang == "te" else deterministic_answer(question, facts))
        return {"answer": ans, "grounded": True, "source": "database", "language": lang, "facts_used": used}

    ql = question.lower()
    if any(k in ql for k in ("win probability", "chance to win", "who will win", "likely to win", "గెలిచే అవకాశం", "గెలుపు")):
        if lang == "te":
            ans, used = _telugu_answer(question, facts, wp)
        else:
            leader = facts["team_a"] if wp["team_a_prob"] >= wp["team_b_prob"] else facts["team_b"]
            ans = (
                f"Based on the deterministic baseline model, {leader} lead: "
                f"{facts['team_a']} {wp['team_a_prob']}% vs {facts['team_b']} {wp['team_b_prob']}%. "
                f"{wp['explanation']}"
            )
            used = ["win_probability"]
        return {"answer": ans, "grounded": True, "source": "deterministic_win_probability", "language": lang, "facts_used": used}

    if not settings.gemini_api_key:
        ans, used = (_telugu_answer(question, facts, wp) if lang == "te" else deterministic_answer(question, facts))
        return {"answer": ans, "grounded": True, "source": "database", "language": lang, "facts_used": used}

    compact_facts = {k: v for k, v in facts.items() if k not in ("batters", "bowlers")}
    compact_facts["top_batters"] = sorted(facts["batters"], key=lambda b: b.get("runs", 0), reverse=True)[:5]
    compact_facts["top_bowlers"] = sorted(facts["bowlers"], key=lambda b: b.get("wickets", 0), reverse=True)[:5]
    lang_instruction = "Respond in Telugu (తెలుగు) using natural conversational Telugu." if lang == "te" else "Respond in English."

    prompt = (
        "You are Krikbuzz Live's grounded cricket assistant. Answer the user's question concisely "
        f"in 1-3 sentences using ONLY the MATCH FACTS JSON below. {lang_instruction}\n"
        "STRICT RULES:\n"
        "- Never invent, estimate, or alter any statistic, player, or event.\n"
        "- If the question cannot be answered strictly from MATCH FACTS, respond: "
        "'The match data does not contain that information.'\n"
        "- Keep tone friendly, crisp, and cricket-focused.\n\n"
        f"MATCH FACTS:\n{json.dumps(compact_facts)}\n\n"
        f"USER QUESTION: {question}"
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

        raw_answer = await asyncio.wait_for(asyncio.to_thread(_call), timeout=6.0)
        if not raw_answer or not validate_numeric_claims(raw_answer, facts):
            ans, used = (_telugu_answer(question, facts, wp) if lang == "te" else deterministic_answer(question, facts))
            return {"answer": ans, "grounded": True, "source": "database_verified_fallback", "language": lang, "facts_used": used}
        return {"answer": raw_answer, "grounded": True, "source": "gemini_grounded", "language": lang, "facts_used": ["match_facts"]}
    except Exception as exc:
        logger.warning("Gemini assistant fallback triggered: %s", exc)
        ans, used = (_telugu_answer(question, facts, wp) if lang == "te" else deterministic_answer(question, facts))
        return {"answer": ans, "grounded": True, "source": "database_fallback", "language": lang, "facts_used": used}
