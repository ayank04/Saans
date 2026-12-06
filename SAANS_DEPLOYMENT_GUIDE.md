# SAANS — Deployment Guide

This guide documents the exact manual steps to deploy the current stabilized SAANS codebase from this repository to **Render** (Backend + Embedded Scheduler) and **Vercel** (Frontend SPA), backed by **Supabase PostgreSQL / PostGIS**.

> [!WARNING]
> During verification on 2026-12-06, the legacy URL `https://saans-api.onrender.com` returned `404` on `/health` and `/api/v1/*` because its `/openapi.json` still served an older unrelated Phase 8 application. Do **not** point Vercel to `https://saans-api.onrender.com/api/v1` unless that Render service has been freshly redeployed from this repository's `main` branch and verified with `/health` and `/api/v1/ingestion/status`.

---

## 1. Prerequisites

1. Commit and push the stabilized repository changes to your target GitHub branch (`main`).
2. Have a **Supabase** (or PostgreSQL 15+ with **PostGIS**) connection string ready in `DATABASE_URL` format:
   ```text
   postgresql+psycopg2://<user>:<url_encoded_password>@<host>:5432/<dbname>?sslmode=require
   ```
3. Obtain upstream API keys:
   - `DATA_GOV_IN_API_KEY` (CPCB resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`)
   - `OPENAQ_API_KEY` (OpenAQ v3 API key)

---

## 2. Backend Deployment on Render

The repository includes an updated `render.yaml` Blueprint at the root:
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`

### Required Render Environment Variables
Set the following secret/runtime variables in Render Service Settings (`Environment`):

| Key | Value / Guidance |
| :--- | :--- |
| `PYTHON_VERSION` | `3.12.0` |
| `DATABASE_URL` | Your Supabase / PostGIS SQLAlchemy connection URL |
| `DATA_GOV_IN_API_KEY` | Your `data.gov.in` API key |
| `OPENAQ_API_KEY` | Your OpenAQ v3 API key |
| `OPENAQ_ENABLED` | `true` |
| `CORS_ORIGINS` | Your deployed Vercel URL (or comma-separated origins, e.g. `https://<your-vercel-app>.vercel.app,http://localhost:5173`) |
| `CPCB_SCHEDULER_ENABLED` | `true` |
| `ENABLE_EMBEDDED_SCHEDULER` | `true` |
| `CPCB_INGESTION_INTERVAL_SECONDS` | `900` |
| `DATA_STALENESS_HOURS` | `3.0` |

> [!NOTE]
> Use single-worker `uvicorn app.main:app` on Render free/starter instances. PostgreSQL advisory locks (`CPCB_ADVISORY_LOCK_ID=84729103`, `OPENAQ_ADVISORY_LOCK_ID=84729104`) prevent overlapping ingestion cycles.

---

## 3. Frontend Deployment on Vercel

1. Connect your GitHub repository in **Vercel**.
2. Set **Root Directory** to `frontend` (`frontend/vercel.json` handles SPA routing and asset rules).
3. Set **Build Command:** `npm run build` and **Output Directory:** `dist`.
4. Configure **Environment Variables** in Vercel:
   ```env
   VITE_API_BASE_URL=https://<your-render-backend-service>.onrender.com/api/v1
   ```
5. Trigger a fresh production deployment so Vite embeds the exact `VITE_API_BASE_URL` at build time.
6. After obtaining your Vercel production domain, tighten `CORS_ORIGINS` on Render from `*` to your exact Vercel origin(s) and redeploy Render if needed.

---

## 4. Post-Deployment Smoke Verification

Replace `<BACKEND_URL>` and `<FRONTEND_URL>` with your newly deployed service URLs:

```powershell
# 1. Backend Health Check
Invoke-RestMethod "<BACKEND_URL>/health"
# Expected: { "status": "ok", "service": "saans-backend" }

# 2. Scheduler & Ingestion Status Check
Invoke-RestMethod "<BACKEND_URL>/api/v1/ingestion/status"
# Expected: scheduler.enabled = true, scheduler.is_running = true, staleness_threshold_hours = 3.0

# 3. Live Citywide Overview Check
Invoke-RestMethod "<BACKEND_URL>/api/v1/overview/summary"
# Expected: measurement_semantics = "cpcb_subindex", valid latest_observation_time

# 4. Trigger On-Demand Sync (optional first-boot seed)
Invoke-RestMethod -Method Post "<BACKEND_URL>/api/v1/ingestion/trigger"
```

Open `<FRONTEND_URL>` in a browser, confirm zero console/network errors across all 8 views (`Overview`, `Air Quality Map`, `Monitoring Coverage`, `Forecasts`, `Why Is the Air Bad?`, `Health Alerts`, `Clean Routes`, `Citizen Reports`), and verify the header pill shows current IST timestamps and a valid freshness tier (`FRESH (0–3H)` when within 3 hours).
