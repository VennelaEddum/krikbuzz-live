# Krikbuzz Live 2.0 — Production Readiness Report & Runbook

> **Status Summary**: Ready for **staging / Render Blueprint deployment in `demo` mode** once production secrets (`JWT_SECRET_KEY`, `CORS_ORIGINS`, `BOOTSTRAP_ADMIN_*`) are supplied. Live **PostgreSQL**, **Redis**, **Gemini AI**, and **CricketData.org** integrations still require one-time live verification against real provisioned services.

---

## 1. Environment Variables Reference

See [.env.production.example](.env.production.example) for placeholder templates. **Never commit `.env` or paste real secrets into frontend code.**

| Variable | Side | Required in Prod | Default / Example | Notes |
| --- | --- | --- | --- | --- |
| `ENVIRONMENT` | Backend | Yes | `production` | Enables strict config validation and disables `/docs`, `/redoc`, `/openapi.json`. |
| `DEBUG` | Backend | Yes | `false` | Must be `false` in production (validated at boot). |
| `JWT_SECRET_KEY` | Backend | **Yes** | 32+ random chars | Backend **refuses to boot** in production with weak/dev secret. |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Backend | No | `10080` (7 days) | Adjust shorter if stricter session expiry is desired. |
| `DATABASE_URL` | Backend | **Yes** | `postgresql+psycopg://...` | Auto-normalizes `postgres://` and `postgresql://`. |
| `REDIS_URL` | Backend | Multi-instance | `redis://redis:6379/0` | Required for 2+ replicas; falls back gracefully to in-memory fan-out if unavailable. |
| `GEMINI_API_KEY` | Backend | Optional | empty | Enables Gemini commentary, moderation, Ask AI, and summaries; deterministic fallbacks remain active when unset. |
| `GEMINI_MODEL` | Backend | No | `gemini-2.5-flash` | Configurable Gemini model ID. |
| `CORS_ORIGINS` | Backend | **Yes** | `https://your-frontend.onrender.com` | Explicit origins only — **no wildcard `*` in production**. |
| `SIMULATOR_ENABLED` | Backend | Primary only | `true` (primary) / `false` (replicas) | Plus PostgreSQL advisory lock `8842101`. |
| `SIMULATOR_INTERVAL_SECONDS` | Backend | No | `3.0` | Demo match ball interval. |
| `CRICKET_DATA_PROVIDER` | Backend | No | `demo` | `demo`, `cricketdata`, `hybrid`, or future `sportmonks`. |
| `CRICKET_API_KEY` | Backend | Only if non-demo | empty | Never exposed to frontend or logged (`httpx` raised to `WARNING`). |
| `CRICKET_SYNC_ENABLED` | Backend | Primary only | `true` (primary) / `false` (replicas) | Only runs if external provider & valid key are configured. |
| `CRICKET_SYNC_INTERVAL_SECONDS` | Backend | No | `60` | Quota-safe default (CricketData.org free tier = 100 hits/day). |
| `CRICKET_SYNC_MAX_MATCHES` | Backend | No | `3` | Limits tracked live matches polled per tick. |
| `CRICKET_PROVIDER_DELAYED` | Backend | No | `true` | Labels free/standard provider feeds honestly as delayed. |
| `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` | Backend | Optional | empty | Creates/promotes admin server-side on boot (use 12+ char password). |
| `VITE_API_URL` | Frontend | Split-domain only | `""` (empty behind Nginx) | Public backend HTTPS URL when hosted on separate domain (e.g. Render). |
| `VITE_WS_URL` | Frontend | Split-domain only | `""` (empty behind Nginx) | Public backend WSS URL when hosted on separate domain (e.g. Render). |

---

## 2. Database Migration Chain & Strategy

1. `0001_initial_schema` — `users`, `matches`, `balls`, `predictions`, `chat_messages`
2. `0002_v2_features` — `win_probability_snapshots`, `player_statistics`, `fantasy_teams`, `fantasy_team_players`, `fantasy_points`, `notifications`, `notification_preferences`, `notification_reads`, `match_summaries`, `fan_polls`, `fan_poll_options`, `fan_poll_votes`
3. `0003_external_providers` — additive provider columns on `matches` + `external_event_key` unique constraint on `balls`

Run migrations (non-destructive):
```bash
cd backend
alembic upgrade head
alembic current
```
- Docker (`backend/Dockerfile`) runs `alembic upgrade head` automatically when `RUN_MIGRATIONS=true` (set `"false"` on replicas).
- Local SQLite dev databases also receive safe additive columns automatically on startup via `init_db()`.

---

## 3. Health Checks & Operational Endpoints

- `GET /api/health` → `{"status": "ok"}` (container / Render liveness probe)
- `GET /api/status` → Operational metadata (DB dialect, Redis state, WS connection count, AI mode, provider mode; **no secrets**)
- `GET /api/providers/status` → Demo & external provider config/quota summary (**no API keys**)
- `GET /healthz` (frontend Nginx) → `200 ok`

---

## 4. Security Audit Summary

- **Strong controls verified**: bcrypt (12 rounds) password hashing, HS256 JWT with `sub`/`iat`/`exp` validation, RBAC (`require_admin`) on simulation/polls/provider routes, Pydantic input validation, SQLAlchemy parameterized ORM queries (only hardcoded static advisory lock integers in `text()`), chat sliding-window rate limit (`5 / 10s`), AI + fallback moderation (`HTTP 422`), `httpx`/`httpcore` loggers raised to `WARNING` to prevent `apikey=` query-string leaks, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` on `/api/auth/`, generic `500` handler without tracebacks, OpenAPI `/docs` disabled when `ENVIRONMENT=production`, zero hardcoded secrets or `dangerouslySetInnerHTML`.
- **Known dependency advisory (moderate/high — deferred major upgrade)**:
  - `npm audit --omit=dev` flagged `react-router` / `react-router-dom` `^6.28.0` (`GHSA-wrjc-x8rr-h8h6`, `GHSA-337j-9hxr-rhxg`, `GHSA-7m2v-44vx-v55w`, `GHSA-x8j4-g9rr-8j87`). Fix requires breaking major upgrade to `react-router-dom@7.18.8`. Current app is a pure client-side SPA (no SSR hydration, no user-controlled redirect paths), mitigating practical exposure; schedule the v7 upgrade in a dedicated branch.
- **Multi-instance rate limiter note**: `SlidingWindowRateLimiter` in [chat_service.py](backend/app/services/chat_service.py) is in-memory per instance. On 2+ replicas, move it to Redis or enforce rate limits at the edge proxy/gateway.
- **Advisory lock scope note**: [real_match_sync.py](backend/app/services/real_match_sync.py) releases PostgreSQL advisory lock `8842102` after selecting targets; keep `CRICKET_SYNC_ENABLED=false` on replicas (already set in `docker-compose.yml`). DB unique constraint `uq_balls_match_external_event` still prevents duplicate deliveries.

---

## 5. Rollback Guidance

- **Application rollback**: Revert Render deploy / Docker image tag to the previous green build (`render.yaml` and `docker-compose.yml` keep schema changes strictly additive and backward-compatible).
- **Database rollback (only if strictly needed)**:
  ```bash
  cd backend
  alembic downgrade 0002_v2_features
  ```
  > Always take a PostgreSQL snapshot before running any downgrade in production.

---

## 6. Common Deployment Errors

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Backend exits on boot: `Refusing to start in production with weak JWT_SECRET_KEY` | `ENVIRONMENT=production` with default/short secret | Set a 32+ char random `JWT_SECRET_KEY`. |
| WebSocket fails with `1006` / never upgrades | Missing proxy `Upgrade` headers or wrong `ws://` vs `wss://` | Use `wss://` on HTTPS sites; verify Nginx `/ws` block or Render backend URL. |
| Browser CORS errors on `/api/*` | `CORS_ORIGINS` missing exact frontend origin or has trailing slash | Set exact `https://your-frontend.onrender.com` with no trailing slash. |
| `alembic upgrade head` fails on `postgres://` URL | Legacy scheme | Already auto-normalized via `normalize_database_url()`. Verify DB network access and credentials. |
| Render free tier spins down / demo resets? | Free web service sleeps on idle; **free Postgres expires** on Render after 30 days | Use paid/persistent Postgres for long-running projects; expect cold-start wake-up on free web tier. |
| External match stays `idle` or `stale` | Missing `CRICKET_API_KEY`, invalid key, or daily quota exhausted | Check `GET /api/providers/status` (no secrets exposed) and verify quota. |
| `frontend` refreshes return `404` on `/live` | Missing SPA rewrite rule | Confirmed configured in both `frontend/nginx.conf` (`try_files`) and `render.yaml` (`routes: rewrite`). |

---

## 7. Security Checklist Before Launch

- [ ] Strong random `JWT_SECRET_KEY` (>= 32 chars) configured in platform secrets.
- [ ] `ENVIRONMENT=production` and `DEBUG=false`.
- [ ] Explicit HTTPS `CORS_ORIGINS` (no `*`).
- [ ] Managed PostgreSQL configured with automated backups.
- [ ] Redis configured with internal-only access (`ipAllowList: []` on Render).
- [ ] `GEMINI_API_KEY` and `CRICKET_API_KEY` stored only on backend (never `VITE_*`).
- [ ] `BOOTSTRAP_ADMIN_PASSWORD` >= 12 chars (or remove env var after admin is created).
- [ ] Only one backend instance has `SIMULATOR_ENABLED=true` and `CRICKET_SYNC_ENABLED=true`.
- [ ] `backend/scripts/verify_live_stack.py` executed against the live staging URL.
- [ ] Plan `react-router-dom` v7 upgrade in a dedicated post-launch PR.
