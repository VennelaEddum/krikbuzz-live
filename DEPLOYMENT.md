# Production Deployment Guide — Krikbuzz Live

This guide covers real-world deployment with **PostgreSQL 16**, **Redis 7 Pub/Sub**, **Google Gemini AI**, **Nginx WebSocket Reverse Proxy**, and **HTTPS/WSS**.

---

## Option 1: Docker Compose on a Cloud VPS (Recommended — Same-Origin `/api` & `/ws`)

### 1. Prepare Production `.env`
```bash
cp .env.production.example .env
# Generate a strong JWT secret:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
# Edit .env with POSTGRES_PASSWORD, JWT_SECRET_KEY, GEMINI_API_KEY, CORS_ORIGINS, BOOTSTRAP_ADMIN_*
```

### 2. Start Full Stack (PostgreSQL + Redis + Backend + Frontend Nginx Proxy)
```bash
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```
- The backend container runs `alembic upgrade head` automatically before starting Uvicorn.
- The frontend Nginx container proxies `/api/` → `http://backend:8000/api/` and `/ws` → `http://backend:8000/ws` with WebSocket `Upgrade` headers and 3600s timeouts.

### 3. Verify Two-Instance Redis Pub/Sub Locally or on Staging
```bash
docker compose --profile multi up --build -d
```
- Primary (`backend-primary`, `SIMULATOR_ENABLED=true`): `http://localhost:8000`
- Replica (`backend-replica`, `SIMULATOR_ENABLED=false`): `http://localhost:8001`
- Run the end-to-end live verifier:
```bash
python backend/scripts/verify_live_stack.py \
  --base-url http://127.0.0.1:8000 \
  --replica-url http://127.0.0.1:8001 \
  --admin-email admin@your-domain.com \
  --admin-password "YOUR_ADMIN_PASSWORD"
```

### 4. Enable HTTPS & WSS (Caddy Reverse Proxy Example)
Point your domain's `A` record to your VPS IP, then run Caddy in front of port `5173`:
```text
krikbuzz.yourdomain.com {
    reverse_proxy 127.0.0.1:5173
}
```
Caddy automatically provisions TLS certificates and upgrades WebSockets (`wss://krikbuzz.yourdomain.com/ws`).

---

## Option 2: Render.com One-Click Blueprint (`render.yaml`)

1. Push this repository to GitHub (ensure `.env` is gitignored and never committed).
2. In Render Dashboard → **Blueprints** → **New Blueprint Instance** → select your repo.
3. Render reads [render.yaml](render.yaml) and provisions:
   - `krikbuzz-postgres` (PostgreSQL)
   - `krikbuzz-redis` (Redis)
   - `krikbuzz-backend` (Docker Web Service — auto-runs `alembic upgrade head`)
   - `krikbuzz-frontend` (Static Site with SPA rewrite)
4. Fill in the prompted `sync: false` secrets:
   - `GEMINI_API_KEY` (backend only, optional)
   - `CRICKET_API_KEY` (backend only, optional — leave empty for `demo` mode)
   - `CORS_ORIGINS` = `https://<your-frontend>.onrender.com`
   - `BOOTSTRAP_ADMIN_EMAIL` & `BOOTSTRAP_ADMIN_PASSWORD` (12+ chars)
   - `VITE_API_URL` = `https://<your-backend>.onrender.com`
   - `VITE_WS_URL` = `wss://<your-backend>.onrender.com`
5. Verify against the live public URL:
```bash
python backend/scripts/verify_live_stack.py --base-url https://<your-backend>.onrender.com
```

See [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md) for the full env var reference, security audit summary, rollback steps, and troubleshooting guide.

---

## Pre-Launch Production Checklist
- [ ] `ENVIRONMENT=production` set (backend refuses to boot with weak `JWT_SECRET_KEY`).
- [ ] `JWT_SECRET_KEY` is a random 32+ char secret.
- [ ] `DATABASE_URL` points to PostgreSQL (auto-normalizes `postgres://` and `postgresql://` to `postgresql+psycopg://`).
- [ ] `alembic upgrade head` succeeded and tables/constraints verified (`uq_balls_match_seq`, `uq_predictions_user_match_cycle_over`).
- [ ] `REDIS_URL` points to Redis and `/api/status` reports `"redis_connected": true`.
- [ ] Only ONE backend instance has `SIMULATOR_ENABLED=true` (plus PostgreSQL advisory lock safety guard).
- [ ] `GEMINI_API_KEY` set on backend only and `/api/status` reports `"ai_provider": "gemini"`.
- [ ] `CORS_ORIGINS` lists exact HTTPS frontend domain(s) (no wildcard `*`).
- [ ] WebSocket proxy passes `Upgrade` / `Connection "upgrade"` headers over `wss://`.
- [ ] Multi-instance note: Per-user chat rate limiter (`SlidingWindowRateLimiter`) is currently in-memory per instance; for multi-instance production, move rate limiting to Redis or enforce at your API gateway.
- [ ] `verify_live_stack.py` passes all checks against the live public URL.
