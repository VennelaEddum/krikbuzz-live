# Krikbuzz Live – AI-Powered Real-Time Cricket Match Centre

A complete full-stack real-time cricket platform built with **React 18 + Vite + Tailwind CSS**, **FastAPI + SQLAlchemy + WebSockets**, **PostgreSQL (with Alembic migrations & SQLite fallback)**, optional **Redis Pub/Sub**, and **Google Gemini AI**.

## Features

- **Always-Live Demo Match (`demo`)**: Self-contained cricket ball simulator generating a realistic delivery every 3 seconds with continuous looping across T20 innings.
- **Pure Derived Scoreboard**: Runs, wickets, overs, extras (wides, no-balls, byes, leg-byes), CRR, target, RRR, strike rotation, batting & bowling cards are computed strictly from persisted `balls` rows.
- **Gapless Real-Time WebSockets (`/ws?matchId=demo&since=0`)**: Atomic replay-to-live handoff with per-client outbound queues and strict sequence deduplication — zero gaps and zero duplicates on reconnect.
- **Over Predictions & Live Leaderboard**: Predict `0-5`, `6-10`, or `11+` runs per over. Enforces one prediction per user per over, auto-locks when an over starts, scores exact (10 pts) / adjacent (3 pts) / miss (0 pts), and broadcasts live leaderboard updates.
- **Fan Chat with Rate Limiting & AI Moderation**: 5 messages / 10 seconds sliding-window rate limit per user. Gemini + conservative local safety fallback blocks abusive/hateful/threatening/spam messages with HTTP `422` before saving or broadcasting.
- **Ask the Match – Grounded AI Assistant**: Retrieval-based grounding layer fetches live DB statistics before querying Gemini, validates numeric claims against facts, and honestly declines questions missing from match data.
- **Async AI Commentary**: Ball deliveries are persisted and broadcast immediately; Gemini commentary enriches asynchronously without blocking the live critical path, with deterministic template fallback.
- **JWT Auth & RBAC**: bcrypt password hashing, JWT authentication, public signup strictly creates `fan` accounts, admin simulation endpoint protected (`POST /api/matches/{id}/simulate`).

## Tech Stack

- **Frontend**: React 18, Vite 6, Tailwind CSS 3, React Router 6, Axios, native WebSocket client, Lucide React
- **Backend**: Python 3.12+/3.14, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt, WebSockets, Uvicorn
- **Database**: PostgreSQL 16 + Alembic migrations (automatic SQLite WAL fallback when `DATABASE_URL` is unset or SQLite)
- **AI**: Google Gemini API via `google-genai` SDK (backend-only) with deterministic fallbacks
- **Scaling (Optional)**: Redis 7 Pub/Sub for multi-instance WebSocket broadcasting

## Quick Start (Windows PowerShell)

### 1. Environment Configuration
```powershell
Copy-Item .env.example .env
# Edit .env to set JWT_SECRET_KEY, DATABASE_URL (PostgreSQL), and optional GEMINI_API_KEY
```

### 2. Backend Setup & Run
```powershell
cd backend
python -m pip install -r requirements.txt
# Run Alembic migrations (when PostgreSQL or SQLite URL is configured):
# alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Create an Admin User (Server-Side)
```powershell
cd backend
python scripts/create_admin.py --email admin@krikbuzz.live --name "Admin"
```

### 4. Frontend Setup & Run
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 5. Run Full Automated QA Suite
```powershell
cd backend
python -m unittest discover -s tests -v
```
*(Works with Python's built-in `unittest` or `pytest tests -v` when pytest is installed.)*

## Docker Deployment
```powershell
docker compose up --build -d
```
- Frontend: `http://localhost:5173`
- Backend API & Swagger: `http://localhost:8000/docs`
- PostgreSQL: `localhost:5432`
- Redis: `localhost:6379`

## Documentation Index
- [ARCHITECTURE.md](ARCHITECTURE.md) — System design, WebSocket replay proof, and 100k concurrent fan scaling blueprint
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) — Exact REST & WebSocket API contract
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — Tables, constraints, indexes, and migrations
- [SETUP_GUIDE.md](SETUP_GUIDE.md) — Step-by-step Windows & Docker setup
- [TESTING.md](TESTING.md) — Automated test suite & QA verification guide
