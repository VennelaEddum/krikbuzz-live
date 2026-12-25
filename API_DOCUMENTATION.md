# API Documentation — Krikbuzz Live

Base URL: `http://localhost:8000`
WebSocket URL: `ws://localhost:8000/ws?matchId=demo&since=0`

## Health & Status
- `GET /api/health` → `{"status": "ok"}`
- `GET /api/status` → Operational status (`ws_connections`, `ai_provider`, `database`, `redis_pubsub`, `simulator_enabled`, `simulator_interval_seconds`). No secrets exposed.

## Authentication
### `POST /api/auth/signup`
Request:
```json
{"email": "fan@example.com", "password": "password123", "name": "CricketFan"}
```
Response (`200`):
```json
{
  "token": "jwt-token",
  "user": {"id": 1, "email": "fan@example.com", "name": "CricketFan", "role": "fan"}
}
```
Errors: `409 Conflict` duplicate email, `422` validation error. Public signup ALWAYS assigns `role: "fan"`.

### `POST /api/auth/login`
Request:
```json
{"email": "fan@example.com", "password": "password123"}
```
Response (`200`): same format as signup. Errors: `401 Unauthorized` invalid credentials.

### `GET /api/auth/me`
Header: `Authorization: Bearer <token>` → returns authenticated user object.

## Matches
- `GET /api/matches` → `{"matches": [...]}`
- `GET /api/matches/{id}` → Full match detail (scoreboard, batting/bowling cards, extras breakdown, target, RRR, recent balls, next predictable over, last over summary).
- `GET /api/matches/{id}/balls?since={seq}` → `{"balls": [...]}` (strictly `seq > since`, ordered ascending).
- `POST /api/matches/{id}/simulate` *(Admin only — `401` unauth, `403` fan)*
  Request: `{"count": 1, "seed": 42, "delivery_type": null, "runs": null, "wicket": null, "reset_cycle": false}`

## Predictions
- `POST /api/matches/{id}/predictions` *(Auth required)*
  Request: `{"innings": 1, "over": 12, "bucket": "6-10"}`
  Valid buckets: `"0-5"`, `"6-10"`, `"11+"`.
  Scoring: Exact = `10`, Adjacent = `3`, Miss = `0`.
  Errors: `400` locked/invalid over, `409` duplicate prediction for same `(user, match, cycle, innings, over)`, `422` invalid bucket.
- `GET /api/matches/{id}/predictions/me` *(Auth required)* → Current user's prediction history.

## Leaderboard
- `GET /api/matches/{id}/leaderboard` → `{"match_id": "demo", "leaderboard": [...]}` ranked by total points DESC, exact predictions DESC, username ASC.

## Fan Chat
- `GET /api/matches/{id}/chat?limit=100` → Approved message history.
- `POST /api/matches/{id}/chat` *(Auth required)*
  Request: `{"text": "What a fantastic six!"}`
  Errors: `429 Too Many Requests` (>5 msgs/10s per user), `422 Unprocessable Entity` blocked by moderation (never saved or broadcast).

## Ask the Match (AI Assistant)
- `POST /api/matches/{id}/ask` *(Auth required)*
  Request: `{"question": "Who is the top scorer?"}`
  Response (`200`): `{"answer": "...", "grounded": true, "source": "database|gemini_grounded|...", "facts_used": [...]}`
- `GET /api/matches/{id}/ask/history` *(Auth required)* → Per-user Q&A history.

## WebSocket `/ws?matchId=demo&since=0`
Server broadcasts JSON messages:
- `type: "ball"`:
```json
{
  "type": "ball",
  "seq": 101,
  "match_id": "demo",
  "innings": 1,
  "over": 12,
  "ball": 3,
  "runs": 4,
  "extras": 0,
  "total_runs": 4,
  "wicket": false,
  "delivery_type": "legal",
  "striker": "R. Sharma",
  "non_striker": "I. Kishan",
  "bowler": "M. Siraj",
  "timestamp": "2026-12-25T12:00:00Z",
  "commentary": "FOUR! Crisp stroke by R. Sharma off M. Siraj, racing to the rope."
}
```
- `type: "commentary_update"`: updates `commentary` asynchronously when Gemini enriches a ball.
- `type: "chat"`: broadcasts approved fan chat messages immediately.
- `type: "leaderboard_update"`: broadcasts updated leaderboard after over settlement.
- `type: "match_cycle"`: notifies clients when the continuous demo match begins a fresh cycle.
