# Testing Guide — Krikbuzz Live

Automated tests live in `backend/tests/` and run with zero external dependencies (isolated temp SQLite database + mocked Gemini calls).

## Run All Tests
```powershell
cd backend
python -m unittest discover -s tests -v
```
Or with pytest (if installed):
```powershell
cd backend
pytest tests -v
```

## Covered Suites
1. `test_auth.py` — Signup, duplicate email (`409`), default `fan` role enforcement, login, wrong password (`401`), unauthorized access (`401`), admin-only `/simulate` (`403` for fan, `200` for admin).
2. `test_cricket_engine.py` — Score calculation, wides, no-balls, byes, leg-byes, legal vs illegal ball counts, wickets (excluding run-out from bowler wickets), strike rotation (odd runs & end of over), bowler rotation, run rate, target, required run rate, innings transitions, continuous match cycle reset with monotonic `seq`.
3. `test_predictions_leaderboard.py` — Valid prediction, invalid bucket (`422`), duplicate rejection (`409`), prediction lock after over start (`400`), exact (`10`) / adjacent (`3`) / miss (`0`) scoring, live leaderboard ranking & accuracy.
4. `test_chat_moderation.py` — Approved chat persistence & WS broadcast, rate limiting (5 msgs / 10s → `429`), abusive/hate/threat blocking (`422`, never saved or broadcast), mocked Gemini moderation rejection & failure fallback.
5. `test_ai_services.py` — Commentary template fallback, mocked Gemini commentary, grounded match Q&A (top scorer, team score, wickets, run rate, sixes, last over, current batters), unavailable question refusal (weather/salary/toss), numeric hallucination rejection guard, Gemini failure fallback.
6. `test_api_contract.py` — Verifies every required route and JSON response shape (`health`, `auth`, `matches`, `balls?since=`, `predictions`, `leaderboard`, `chat`, `ask`, `simulate`).
7. `test_websocket_and_load.py` — **50 simultaneous WebSocket clients**, live broadcast latency measurement (`<1s` requirement), reconnection replay (`since=N`) with zero gaps and zero duplicates during concurrent live delivery generation.

## Frontend Build Verification
```powershell
cd frontend
npm run build
```
