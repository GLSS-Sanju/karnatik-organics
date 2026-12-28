# Load Testing Runbook & Honest Capacity Report — Karnatik Organics

> **Important Honesty Notice:** No live 100 / 500 / 1,000 / 5,000 concurrent-user benchmark has been executed in this local workspace yet because neither `k6`, `locust`, nor `redis-server` is installed on this Windows machine. **Do not claim a concurrency number until you run the staged tests below on your actual target server hardware.**

## 1. Prerequisites (Install on Test Machine Only)
- **Option A — k6:**
  - Ubuntu: follow official k6 apt repo (`sudo apt install k6`)
  - Windows: `winget install k6.k6`
- **Option B — Locust:**
  - `pip install locust` (inside a separate test venv, not production)
- **Optional (recommended for multi-worker tests):** local Redis (`sudo apt install -y redis-server` bound strictly to `127.0.0.1`) + `pip install redis` and `REDIS_URL=redis://127.0.0.1:6379/0`.

## 2. Seed an Isolated 100,000-User Test Database
Never run synthetic data generation against your production database.

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\seed_load_test_data.py `
  --database-url "sqlite:///./load_test_karnatik.db" `
  --users 100000 `
  --orders 50000 `
  --batch-size 2000
```
*(For realistic concurrency measurements, use a separate PostgreSQL or MySQL/MariaDB test database rather than SQLite, since SQLite allows only one writer at a time.)*

## 3. Run Staged Tests (100 → 500 → 1,000 → 5,000 Concurrent Users)
Point the test tool at your **Nginx** gateway (`http://127.0.0.1:8080`) with `APP_ENV=production`, `EXTERNAL_MEDIA_WORKER=true`, and multiple Gunicorn workers running.

### With k6
```bash
BASE_URL=http://127.0.0.1:8080 k6 run --summary-export=load_summary.json tests/load/load_test.js
```

### With Locust (step-by-step)
```bash
locust -f tests/load/locustfile.py --host http://127.0.0.1:8080 --headless -u 100 -r 10 -t 1m
locust -f tests/load/locustfile.py --host http://127.0.0.1:8080 --headless -u 500 -r 25 -t 1m
locust -f tests/load/locustfile.py --host http://127.0.0.1:8080 --headless -u 1000 -r 50 -t 1m
locust -f tests/load/locustfile.py --host http://127.0.0.1:8080 --headless -u 5000 -r 100 -t 1m
```

## 4. Results Table (Fill After Running Against Real Hardware)

| Concurrent Users | Avg / p50 (ms) | p95 (ms) | p99 (ms) | RPS | Error % | CPU / RAM Peak | DB Connections Peak | Status |
|---:|---:|---:|---:|---:|---:|---|---|---|
| 100 | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | Not yet run |
| 500 | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | Not yet run |
| 1,000 | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | Not yet run |
| 5,000 | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | Not yet run |

- **Measured Breaking Point:** _TBD after live run._

## 5. Known Architectural Constraints & Remaining Risks
- **Single physical server ceiling:** 100,000 *registered* users is easily handled in PostgreSQL/MySQL with the new composite indexes (`0006_perf_indexes`). However, 5,000 *simultaneous active* users hitting dynamic write endpoints (checkout/login/Argon2id hashing) on a single small box will saturate CPU quickly because Argon2id (`time_cost=3, memory_cost=65536`) is intentionally CPU/memory-hard.
- **Nginx micro-cache & Redis:** Anonymous storefront traffic scales dramatically with Nginx `ko_public_cache` and Redis (`REDIS_URL`). Without Redis, rate limits are per-worker.
- **Dependency CVEs pending venv upgrade:** `requirements.txt` floors were raised to `cryptography>=50.0.0,<51.0.0` and `pytest>=9.0.3,<10.0.0`, while `pillow 13.0.0` had `CVE-2026-137940` with no fixed version listed by `pip-audit` at audit time. Upgrade `backend/.venv` and re-run `pip-audit` before production launch.
- **Encrypted PII partial-name search:** Because customer name/email/mobile are Fernet-encrypted at rest, `/admin/customers` now uses exact blind-index lookup (`email_hash`, `mobile_hash`, UUID) instead of full-table scans.
- **Media transcoding:** `ffmpeg`/`ffprobe` and `pillow-heif` must be installed on the host running `karnatik-media-worker.service` for live video & HEIC conversion.
