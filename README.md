# Krikbuzz Live 2.0 — AI-Powered Real-Time Cricket Match Centre

**Krikbuzz Live 2.0** is a full-stack real-time cricket platform built with **React 18 + Vite + Tailwind CSS**, **FastAPI + SQLAlchemy 2.0 + WebSockets**, **PostgreSQL (with Alembic migrations and local SQLite WAL fallback)**, optional **Redis Pub/Sub**, and **Google Gemini AI** with deterministic fallbacks.

It features a **JioHotstar-inspired dark navy/blue OTT interface**, an always-live demo cricket simulator (`demo`), and an extensible external cricket data provider architecture (with a **CricketData.org / CricAPI v1** adapter).

> **Verification Transparency**: Core application logic, demo mode, WebSocket replay, security controls, and mocked provider/Redis/Gemini integrations are tested locally. Live external **CricketData.org**, **Google Gemini**, **PostgreSQL**, **Redis**, and **Docker container builds** have **not** all been verified against live provisioned services yet.

---

## Features

### Live Cricket & Streaming Experience
- **OTT-Inspired Dark Navy/Blue Interface**: Responsive desktop top-nav/sidebar layout and mobile navigation featuring a full-bleed hero showcase, horizontal carousels, and a 5-tab Live Match Centre (`OVERVIEW`, `SCORECARD`, `COMMENTARY`, `ANALYTICS`, `PLAYERS`).
- **Live Scoreboard Without Page Reload**: Runs, wickets, overs, extras, CRR, target, RRR, striker/non-striker, bowler, partnerships, and recent deliveries update automatically over WebSockets with zero page refreshes.
- **Gapless Ball-by-Ball Commentary & Replay (`/ws?matchId=demo&since=0`)**: Atomic replay-to-live handoff with monotonic sequence numbers, backpressure-aware outbound queues, and automatic reconnect replay (`0` gaps, `0` duplicates verified locally).
- **Demo Cricket Simulator (`demo`)**: Self-contained continuous T20 simulator running every 3 seconds (configurable) with pure derived scoreboards computed from persisted `balls` rows.
- **External Cricket Data Provider Architecture**: Clean pluggable provider interface (`demo`, `cricketdata`, `hybrid`, and an extensibility slot for `sportmonks`). Supports scorecard-only matches without fabricating fake ball events, deduplicates genuine deliveries by `external_event_key`, and enforces quota-aware backoff.
- **Honest Source Labels**: `DEMO SIMULATOR`, `DEMO`, `LIVE DATA`, and `DELAYED` badges plus amber delayed/scorecard-only notices on match cards, the home hero banner, and `/live`.

### Analytics, AI & Fan Engagement (Krikbuzz Live 2.0)
- **Win Probability Predictor**: Deterministic baseline probability engine (explicitly labeled `deterministic_baseline` with uncertainty band — not an ML claim) updated on each ball/sync with live timeline chart.
- **Advanced Cricket Analytics**: Runs per over, score progression, wickets timeline, batting/bowling breakdowns (including maidens), and partnerships derived from persisted match data.
- **Player vs Player Comparison**: Side-by-side batting/bowling comparison and head-to-head matchups.
- **Fantasy Cricket XI**: Build an 11-player team with captain (`2x`) and vice-captain (`1.5x`) multipliers, idempotent ball-level point ledger, lock enforcement, and leaderboard (clearly labeled Demo vs Official scoring).
- **Over Predictions & Leaderboard**: Predict `0-5`, `6-10`, or `11+` runs per over (one prediction per user per over, auto-locked on over start, scored `10`/`3`/`0` pts) with live leaderboard updates.
- **Smart Match Notifications**: Persistent, deduplicated notifications (wickets, milestones, boundaries, over summaries, innings/match completion) with read receipts, unread badge, and user preferences.
- **Ask the Match AI (Voice + English & Telugu)**: Retrieval-grounded assistant that queries stored match facts before calling Gemini, validates numeric claims against retrieved stats, declines unavailable data honestly, and supports browser speech-to-text/text-to-speech with typed fallback.
- **AI Match Summaries & Turning Points**: Cached innings/over/final summaries generated asynchronously (Gemini with deterministic fallback) so live score delivery is never blocked.
- **Fan Zone — Chat & Polls**: Live chat with `5 messages / 10s` per-user rate limiting and Gemini + local fallback moderation (`HTTP 422`), plus fan polls with DB-enforced single-vote integrity and admin controls.
- **Authentication & RBAC**: bcrypt password hashing (12 rounds), HS256 JWT authentication, public signup strictly creates `fan` users, and admin-only endpoints protect simulation, poll creation/closing, and external provider discovery/tracking/syncing.

---

## Technology Stack

- **Frontend**: React 18, Vite 6, Tailwind CSS 3, React Router 6, Axios, native WebSocket client, Lucide React
- **Backend**: Python 3.12+/3.14, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt, httpx, WebSockets, Uvicorn
- **Database**: PostgreSQL 16 + Alembic migrations (`0001` → `0002` → `0003`) with automatic SQLite WAL fallback for local development
- **AI**: Google Gemini API (`google-genai` SDK, backend-only) with deterministic fallbacks
- **External Data**: CricketData.org / CricAPI v1 REST adapter (backend-only, optional)
- **Scaling (Optional)**: Redis 7 Pub/Sub for multi-instance WebSocket broadcasting

---

## Project Folder Structure

```text
Krikbuzz-Live/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app, security headers, lifespan, /ws
│   │   ├── config.py              # Pydantic settings & production checks
│   │   ├── database.py            # SQLAlchemy engine, pool & additive SQLite check
│   │   ├── models/                # ORM models (User, Match, Ball, v2 features)
│   │   ├── schemas/               # Request/response Pydantic schemas
│   │   ├── routers/               # REST routes (auth, matches, providers, v2)
│   │   ├── services/              # Engine, simulator, WS manager, AI, sync worker
│   │   │   └── providers/         # Pluggable adapters (base, demo, cricketdata, registry)
│   │   └── utils/                 # bcrypt/JWT security & FastAPI dependencies
│   ├── migrations/versions/       # Alembic: 0001, 0002_v2_features, 0003_external_providers
│   ├── scripts/                   # create_admin.py, verify_live_stack.py
│   ├── tests/                     # unittest / pytest suite (31 tests)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.js          # Axios REST & WS base URL config
│   │   ├── context/               # AuthContext, MatchContext (persistent WS + replay)
│   │   ├── components/            # OTT UI, ScoreboardCard, MatchCard, Charts, Chat, Polls
│   │   └── pages/                 # Home, LiveMatch, Scorecard, Analytics, Fantasy, AskAI, etc.
│   ├── Dockerfile
│   ├── nginx.conf                 # Reverse proxy for /api/, /ws, SPA fallback & headers
│   └── package.json
├── docker-compose.yml             # Postgres, Redis, Backend (+ multi-instance profile), Nginx
├── render.yaml                    # Render.com Blueprint (Postgres, Key Value, Backend, Static)
├── .env.example                   # Local placeholder config
├── .env.production.example        # Production placeholder config
├── DEPLOYMENT.md                  # Docker Compose & Render deployment guide
└── PRODUCTION_READINESS.md        # Production checklist, security audit & runbook
```

---

## Local Setup (Windows PowerShell)

### 1. Environment Configuration
```powershell
Copy-Item .env.example .env
```
Edit `.env` with placeholder-replaced local values as needed (no external API key is required to run in `demo` mode):

```env
ENVIRONMENT=development
DEBUG=false
JWT_SECRET_KEY=replace-with-a-strong-random-64-char-secret
DATABASE_URL=sqlite:///./backend/krikbuzz_live.db
# REDIS_URL=redis://localhost:6379/0
GEMINI_API_KEY=
CRICKET_DATA_PROVIDER=demo
CRICKET_API_KEY=
SIMULATOR_ENABLED=true
SIMULATOR_INTERVAL_SECONDS=3.0
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
```

> **Security**: Never put `GEMINI_API_KEY`, `CRICKET_API_KEY`, or `JWT_SECRET_KEY` in `VITE_*` variables or commit `.env`.

### 2. Backend Setup & Run
```powershell
cd backend
python -m pip install -r requirements.txt
# Optional for PostgreSQL or fresh Alembic DB:
# alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Create an Admin Account (Server-Side)
```powershell
cd backend
python scripts/create_admin.py --email admin@example.com --name "Krikbuzz Admin"
```

### 4. Frontend Setup & Run
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Testing

### Backend Test Suite
```powershell
cd backend
python -m unittest discover -s tests -v
```
*(Or run `pytest tests -v` when `pytest` is installed.)*

### Frontend Production Build
```powershell
cd frontend
npm run build
```

---

## Deployment Overview (Render.com & Docker)

- **Render Blueprint (`render.yaml`)**: Provisions `krikbuzz-postgres` (PostgreSQL), `krikbuzz-redis` (`type: keyvalue`), `krikbuzz-backend` (Docker Web Service running `alembic upgrade head` on start with `/api/health` check), and `krikbuzz-frontend` (Static Site with SPA rewrite). Fill in `sync: false` secrets (`CORS_ORIGINS`, `VITE_API_URL`, `VITE_WS_URL`, optional `GEMINI_API_KEY`, optional `CRICKET_API_KEY`, and `BOOTSTRAP_ADMIN_*`) in the Render Dashboard.
- **Docker Compose**: Run `docker compose up --build -d` (or `--profile multi` for a second replica verifying Redis Pub/Sub).

For full instructions, health-check endpoints, rollback steps, security audit findings, and troubleshooting:
- [DEPLOYMENT.md](DEPLOYMENT.md) — Step-by-step Docker Compose and Render deployment instructions
- [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md) — Environment reference, migration chain, security checklist, and known limitations

### Additional Documentation
- [ARCHITECTURE.md](ARCHITECTURE.md) — System design and WebSocket replay architecture
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) — REST & WebSocket API reference
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — Tables, constraints, and indexes
- [SETUP_GUIDE.md](SETUP_GUIDE.md) — Local environment guide
- [TESTING.md](TESTING.md) — Test suite overview
