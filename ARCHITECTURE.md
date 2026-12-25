# Architecture — Krikbuzz Live

## High-Level Flow
```text
React 18 Frontend (Vite + Tailwind + WebSocket Client)
        │  REST (Axios + JWT)              │  WS (/ws?matchId=demo&since=N)
        ▼                                  ▼
FastAPI Backend (Uvicorn ASGI) ◄──► WebSocketManager (Per-client outbound queues)
   │          │          │                 │
   │          │          │                 ▼ (Optional)
   │          │          │           Redis Pub/Sub
   ▼          ▼          ▼
SQLAlchemy  Cricket    Google Gemini AI (Backend-only)
ORM Layer   Engine &   - Async Commentary (non-blocking)
   │        Simulator  - Chat Moderation Gate (HTTP 422)
   ▼                   - Grounded Q&A + Numeric Verifier
PostgreSQL 16 (or SQLite WAL fallback)
```

## Key Architectural Guarantees

### 1. Single Source of Truth for Cricket State
`app/services/cricket_engine.py` contains zero mutable global state. `compute_match_state()` deterministically calculates score, wickets, overs, extras, CRR, target, RRR, strike rotation, batter lines, bowler lines, and over completion purely from ordered persisted `balls` rows.

### 2. Gapless, Duplicate-Free WebSocket Replay-to-Live Handoff
When a client connects to `/ws?matchId=demo&since=95`:
1. Client is registered in `rooms[match_id]` with `replaying=True`, `last_sent_seq=95` under the room lock.
2. Missed balls (`seq > 95`, ascending) are fetched from the database.
3. Any live ball committed & broadcast during the DB query is appended to `client.pending_balls`.
4. After sending DB replay rows (updating `last_sent_seq`), under the room lock the server sorts and drains `pending_balls`, sends only items where `seq > last_sent_seq`, and flips `replaying=False`.
5. Each client has a dedicated async sender task and bounded outbound `asyncio.Queue(maxsize=500)` so a slow client never stalls healthy clients.
6. `BallSimulator` acquires a per-match lock around `generate -> DB commit -> broadcast`, guaranteeing strictly ascending `seq` delivery.

### 3. Non-Blocking AI Critical Path
- Every delivery is persisted and broadcast immediately with deterministic template commentary.
- If `GEMINI_API_KEY` is configured, commentary enhancement runs in a background `asyncio.Task`, updates the DB row, and pushes a `commentary_update` WS event.

### 4. Grounded AI Assistant
`build_match_facts()` extracts structured stats purely from DB-derived match state. Out-of-scope questions (weather, salaries, umpire names, toss winner, future predictions) are refused honestly. When Gemini returns an answer, `validate_numeric_claims()` verifies numbers against the retrieved facts JSON before returning; any ungrounded numeric claim triggers the deterministic database fallback.

## Scaling Roadmap for 100,000 Concurrent Fans
> Note: Only **50 simultaneous WebSocket clients** have been load-tested locally. Scaling to 100,000 concurrent fans requires the infrastructure below and dedicated distributed load testing.

1. **Horizontal WebSocket Gateway Tier**: Run multiple stateless FastAPI/ASGI gateway nodes behind a Layer-4/Layer-7 load balancer (Nginx/ALB/Envoy) with TCP tuning (`ulimit -n`, ephemeral ports). At ~5k–10k idle sockets per node, 10–20 nodes handle 100k connections.
2. **Distributed Fan-Out Broker**: Replace single-instance in-memory broadcast with **Redis Pub/Sub Cluster** or **NATS JetStream / Kafka** so the simulator publishes once and every gateway fans out to its local sockets.
3. **Database Read Replicas & Caching**: Place the hot match state and recent balls ring buffer (last ~300 balls) in **Redis** so reconnect replays (`since=last_seq`) hit memory instead of PostgreSQL. Route cold historical queries to PostgreSQL read replicas.
4. **Coalescing & Backpressure**: Bounded per-connection queues disconnect stalled clients cleanly (who catch up automatically via `since`). Under extreme bursts, coalesce `commentary_update` / `leaderboard_update` events.
5. **Decoupled Simulator Worker**: Run the simulator as a single leader-elected worker (e.g., Redis distributed lock / Postgres advisory lock) separate from WebSocket gateway pods.
6. **CDN & Edge Rate Limiting**: Serve the static React bundle via CDN and enforce IP-level rate limits + JWT validation at the API gateway edge.
