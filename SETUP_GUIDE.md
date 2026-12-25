# Setup Guide — Krikbuzz Live (Windows & Docker)

## Option A: Local Development on Windows PowerShell

### Prerequisites
- Python 3.12+ (tested on Python 3.14.2)
- Node.js 18+ and npm (tested on Node v22.13.0)
- Optional: PostgreSQL 16, Redis 7, Google Gemini API key

### Step 1: Configure Environment
```powershell
Copy-Item .env.example .env
```
If PostgreSQL is not running locally, leave `DATABASE_URL` pointing to SQLite (`sqlite:///./backend/krikbuzz_live.db`). For PostgreSQL:
```env
DATABASE_URL=postgresql+psycopg://krikbuzz:yourpassword@localhost:5432/krikbuzz_live
```
To enable live Google Gemini commentary, moderation, and Q&A:
```env
GEMINI_API_KEY=your-google-gemini-api-key
```

### Step 2: Backend
```powershell
cd backend
python -m pip install -r requirements.txt
alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Verify: `http://127.0.0.1:8000/api/health` returns `{"status":"ok"}`.

### Step 3: Create Demo Admin Account
```powershell
cd backend
python scripts/create_admin.py --email admin@krikbuzz.live --name "Krikbuzz Admin"
```

### Step 4: Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api` and `/ws` directly to `http://127.0.0.1:8000`.

## Option B: Docker Compose (PostgreSQL + Redis + Backend + Frontend)
```powershell
docker compose up --build -d
docker compose logs -f backend
```
Open `http://localhost:5173`.
