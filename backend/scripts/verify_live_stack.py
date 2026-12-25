"""End-to-end verification script for a deployed Krikbuzz Live stack.

Run against a live deployment with PostgreSQL, Redis (1 or 2 instances), and Gemini API:
  python backend/scripts/verify_live_stack.py ^
    --base-url http://127.0.0.1:8000 ^
    --replica-url http://127.0.0.1:8001 ^
    --admin-email admin@krikbuzz.live --admin-password yourpass
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import uuid

import httpx
import websockets


def _ws_url_from_http(base_url: str, match_id: str, since: int) -> str:
    if base_url.startswith("https://"):
        ws_base = "wss://" + base_url[len("https://"):]
    elif base_url.startswith("http://"):
        ws_base = "ws://" + base_url[len("http://"):]
    else:
        raise ValueError(f"Unsupported URL scheme: {base_url}")
    return f"{ws_base.rstrip('/')}/ws?matchId={match_id}&since={since}"


async def verify_two_instance_ws(primary_url: str, replica_url: str, admin_token: str) -> None:
    headers = {"Authorization": f"Bearer {admin_token}"}
    async with httpx.AsyncClient(timeout=15.0) as client:
        detail = (await client.get(f"{primary_url}/api/matches/demo")).json()
        since = int(detail["latest_seq"])

        ws_a = await websockets.connect(_ws_url_from_http(primary_url, "demo", since), open_timeout=10)
        ws_b = await websockets.connect(_ws_url_from_http(replica_url, "demo", since), open_timeout=10)
        await asyncio.sleep(0.25)

        sim = await client.post(
            f"{primary_url}/api/matches/demo/simulate",
            json={"count": 1, "delivery_type": "legal", "runs": 4},
            headers=headers,
        )
        assert sim.status_code == 200, f"Simulate failed: {sim.status_code} {sim.text}"
        expected_seq = int(sim.json()["latest_ball"]["seq"])

        async def _wait_for_seq(ws, target: int) -> dict:
            deadline = time.time() + 5.0
            while time.time() < deadline:
                raw = await asyncio.wait_for(ws.recv(), timeout=5.0)
                msg = json.loads(raw)
                if msg.get("type") == "ball" and int(msg["seq"]) == target:
                    return msg
            raise TimeoutError(f"Did not receive ball seq={target}")

        got_a, got_b = await asyncio.gather(_wait_for_seq(ws_a, expected_seq), _wait_for_seq(ws_b, expected_seq))
        await ws_a.close()
        await ws_b.close()
        assert got_a["seq"] == expected_seq and got_b["seq"] == expected_seq
        print(f"[PASS] Two-instance Redis Pub/Sub: seq={expected_seq} delivered on both primary & replica!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify a live Krikbuzz Live deployment.")
    parser.add_argument("--base-url", required=True, help="Primary backend (or public proxy) URL")
    parser.add_argument("--replica-url", default=None, help="Optional second backend instance URL for Redis Pub/Sub test")
    parser.add_argument("--admin-email", default=None, help="Optional admin email for simulation test")
    parser.add_argument("--admin-password", default=None, help="Optional admin password")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    with httpx.Client(timeout=15.0) as client:
        # 1. Health & Status
        h = client.get(f"{base}/api/health")
        assert h.status_code == 200 and h.json() == {"status": "ok"}, f"Health failed: {h.text}"
        st = client.get(f"{base}/api/status").json()
        print(f"[PASS] Health & Status: db={st.get('database')} ai={st.get('ai_provider')} redis_connected={st.get('redis_connected')} instance={st.get('instance_id')}")

        # 2. Signup / Login persistence
        suffix = uuid.uuid4().hex[:8]
        email = f"verify-{suffix}@example.com"
        su = client.post(f"{base}/api/auth/signup", json={"email": email, "password": "password123", "name": f"Verify{suffix}"})
        assert su.status_code == 200, f"Signup failed: {su.status_code} {su.text}"
        token = su.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        li = client.post(f"{base}/api/auth/login", json={"email": email, "password": "password123"})
        assert li.status_code == 200, f"Login failed: {li.status_code} {li.text}"
        print("[PASS] Auth signup & login verified.")

        # 3. Match & Balls
        detail = client.get(f"{base}/api/matches/demo").json()
        assert detail["id"] == "demo"
        balls = client.get(f"{base}/api/matches/demo/balls?since=0").json()["balls"]
        print(f"[PASS] Match detail & balls persistence verified (balls={len(balls)}, score={detail['total_runs']}/{detail['total_wickets']}).")

        # 4. Prediction
        next_over = detail.get("next_predictable_over")
        if next_over is not None:
            pr = client.post(
                f"{base}/api/matches/demo/predictions",
                json={"innings": detail["current_innings"], "over": next_over, "bucket": "6-10"},
                headers=headers,
            )
            assert pr.status_code == 201, f"Prediction failed: {pr.status_code} {pr.text}"
            print(f"[PASS] Prediction submitted for innings {detail['current_innings']} over {next_over}.")

        # 5. Chat & Moderation
        chat_ok = client.post(f"{base}/api/matches/demo/chat", json={"text": "Great live match verification!"}, headers=headers)
        assert chat_ok.status_code == 201, f"Approved chat failed: {chat_ok.status_code} {chat_ok.text}"
        chat_bad = client.post(f"{base}/api/matches/demo/chat", json={"text": "You are a fucking idiot"}, headers=headers)
        assert chat_bad.status_code == 422, f"Moderation failed to block (expected 422): {chat_bad.status_code}"
        print("[PASS] Chat approved + moderation blocked abusive message with HTTP 422.")

        # 6. Ask the Match (AI grounding + refusal)
        ask_ok = client.post(f"{base}/api/matches/demo/ask", json={"question": "What is the current run rate?"}, headers=headers)
        assert ask_ok.status_code == 200 and "answer" in ask_ok.json()
        ask_ref = client.post(f"{base}/api/matches/demo/ask", json={"question": "What is the weather forecast tomorrow?"}, headers=headers)
        assert "does not contain" in ask_ref.json()["answer"].lower(), f"Expected refusal, got: {ask_ref.json()}"
        print(f"[PASS] Ask the Match verified (source={ask_ok.json().get('source')}).")

        # 7. Optional Admin + Two-instance Redis Pub/Sub check
        if args.replica_url and args.admin_email and args.admin_password:
            adm = client.post(f"{base}/api/auth/login", json={"email": args.admin_email, "password": args.admin_password})
            assert adm.status_code == 200, f"Admin login failed: {adm.status_code}"
            asyncio.run(verify_two_instance_ws(base, args.replica_url.rstrip("/"), adm.json()["token"]))

    print("\nALL LIVE STACK CHECKS PASSED!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
