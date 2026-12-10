# London Prayer Time Backend (`london_prayer_time_backend`)

[![Run Django Unit & API Tests](https://github.com/towhidulhaque/london_prayer_time_backend/actions/workflows/ci_and_tests.yml/badge.svg)](https://github.com/towhidulhaque/london_prayer_time_backend/actions/workflows/ci_and_tests.yml)

Django REST Framework backend that aggregates daily prayer and Iqama schedules across mosques in **London, Ontario, Canada**, using **London Muslim Mosque (ID 4)** as the common Adhan source, extracting Friday Khutbah/Prayer announcements, filtering out `N/A` Iqama entries, and highlighting upcoming vs. passed Iqama times.

---

## Key Features
- **Day-Wise REST API (`GET /api/prayers/?date=YYYY-MM-DD`)**: Groups schedules into `Fajr`, `Dhuhr`, `Asr`, `Maghrib`, and `Isha` with `common_adhan_time` from London Muslim Mosque, excludes `N/A` Iqama rows, annotates each mosque row with `"status": "upcoming"` or `"passed"`, and attaches Friday remarks.
- **Mobile HTML Preview (`GET /api/mobile/?date=YYYY-MM-DD`)**: Phone-sized card layout displaying upcoming Iqama rows in **light green** (`#dcfce7`) and passed Iqama rows in **light red** (`#fee2e2`).
- **Interactive Swagger UI (`GET /swagger/`)**: OpenAPI 3.0 documentation powered by `drf-spectacular`.
- **Automated Ingestion (`ingest_prayers` & `POST /api/ingest/`)**: Fetches schedules from `muslimhub.net` in `America/Toronto` time and invalidates daily caches on update.

---

## Quick Start with Docker

```bash
git clone https://github.com/towhidulhaque/london_prayer_time_backend.git
cd london_prayer_time_backend

# 1. Build and start the container
docker compose up --build -d

# 2. Run the automated test suite
docker compose exec web python manage.py test

# 3. Ingest prayer times for today (America/Toronto) or a specific date
docker compose exec web python manage.py ingest_prayers
docker compose exec web python manage.py ingest_prayers --date 2026-05-12
```

Open **`http://localhost:8000/swagger/`** for Swagger UI or **`http://localhost:8000/api/mobile/`** for the mobile preview.

---

## API Endpoints Summary

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/prayers/?date=YYYY-MM-DD` | Day-wise prayer & Iqama JSON (defaults to today in `America/Toronto`) |
| `GET` | `/api/mobile/?date=YYYY-MM-DD` | Mobile-responsive HTML preview with light green/red status rows |
| `POST` | `/api/ingest/?date=YYYY-MM-DD` | Trigger prayer ingestion (supports optional `X-Ingest-Key` header) |
| `GET` | `/api/health/` | Health check endpoint (`{"status": "ok"}`) |
| `GET` | `/swagger/` | Interactive Swagger UI |

---

## Nightly 12:00 AM Cron & Free Hosting ($0 Stack)
- **Local / VPS Crontab:**
  ```cron
  0 0 * * * docker exec london_prayer_time_web python manage.py ingest_prayers >> /var/log/london_prayer_ingest.log 2>&1
  ```
- **Free Cloud Deployment:**
  1. Provision a free PostgreSQL database on **Neon** or **Supabase** and set `DATABASE_URL`.
  2. Deploy the `Dockerfile` on a free **Render** Web Service with `INGEST_API_KEY` set.
  3. Add `BACKEND_URL` and `INGEST_API_KEY` to your GitHub repository secrets so `.github/workflows/nightly_ingest.yml` triggers `POST /api/ingest/` every night at 12:00 AM `America/Toronto`.
