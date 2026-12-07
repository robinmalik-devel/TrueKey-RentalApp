# TrueKey

An AI-powered rental app where every flat is filmed live in the app, every owner and tenant passes KYC, and an AI plus a human verifier check each listing before it goes live.

**Core promise:** live-captured listings, verified owners and tenants, explicit tenant-preference tags (couples, bachelors, pets, safety), and a digital move-in with a signed, photo-backed condition report.

## Stack

- **Backend:** Django 5.2 + Django REST Framework, JWT auth (SimpleJWT), OpenAPI via drf-spectacular
- **Data:** PostgreSQL with pgvector
- **Workers:** Celery + Redis (queues for media processing, AI checks and notifications)
- **AI:** Claude for listing verification and natural-language search
- **Ops:** Docker Compose, Gunicorn/Uvicorn, Sentry

## Repo layout

```
backend/
  apps/
    accounts/  # users, OTP login, /me
    listings/  # listing model, public search API, seed_listings command
    core/      # base models, health check
  requirements/
    base.txt   # runtime dependencies
    dev.txt    # test and lint tools (pytest, ruff, pre-commit)
frontend/      # Vite + React + TypeScript web app
```

## Getting started

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements/dev.txt
cp .env.example .env              # then fill in secrets
docker compose up -d db redis
cd backend && python manage.py migrate
python manage.py seed_listings    # sample owners and listings (add --reset to redo)
python manage.py runserver        # API docs at http://localhost:8000/api/docs/
pytest                            # from backend/
```

Web app (in a second terminal, with Django running on :8000):

```bash
cd frontend && npm install && npm run dev   # http://localhost:5173
```

Vite proxies `/api` to Django, so no CORS setup is needed in dev.

Logging in locally: dev settings set `OTP_DEV_ECHO_CODE = True`, so the code is returned by the API and shown on the login screen. No worker or SMS provider needed. To exercise the real SMS path instead, run a worker (codes are printed by `ConsoleSMSBackend`):

```bash
celery -A config worker -Q default,notify --pool=solo -l info   # --pool=solo on macOS
```

## Listing lifecycle

```
draft ──submit──▶ in_review ──approve (admin)──▶ live ──archive──▶ archived
  ▲                  │
  └──withdraw / send back (admin, with a review note)
```

Owners edit only drafts. Reviewers approve or send back from Django admin
(Listings → select → action); write the reason in the listing's review note
before sending it back and the owner sees it.

## API (v1)

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/health/` | none | DB and Redis check (503 if degraded) |
| POST | `/api/v1/auth/otp/request/` | none | Send a 6-digit login code by SMS |
| POST | `/api/v1/auth/otp/verify/` | none | Exchange phone + code for JWTs; creates the user on first login |
| POST | `/api/v1/auth/token/refresh/` | none | New access token from a refresh token |
| POST | `/api/v1/auth/logout/` | none | Revoke a refresh token (send `{"refresh": ...}`) |
| GET/PATCH | `/api/v1/me/` | JWT | Profile; set `name` and `role` (tenant or owner) |
| GET | `/api/v1/listings/` | none | Search live listings. Filters: `q`, `city`, `min_rent`, `max_rent`, `bedrooms` (minimum), `property_type`, `furnishing`, `preferences` (comma-separated, all must match), `lat`+`lng`+`radius_km`; `ordering` = `newest`, `rent_asc`, `rent_desc`, `distance`; `page` |
| GET | `/api/v1/listings/{id}/` | none | Listing detail (exact address hidden, location rounded to ~100 m) |
| GET | `/api/v1/listings/filters/` | none | Cities with live listings, cities owners can list in (with map centres), and labels for all tags |
| GET/POST | `/api/v1/my/listings/` | JWT, owner | The owner's listings in every status; create a draft |
| GET/PATCH/DELETE | `/api/v1/my/listings/{id}/` | JWT, owner | Read, edit or delete a draft |
| POST | `/api/v1/my/listings/{id}/submit/` · `withdraw/` · `archive/` | JWT, owner | Draft → in review → draft; live → archived |

## Status

Phase 1: phone login, public listing search, and owners creating listings with a review step, all in the web app. KYC, live capture and visit booking are next.
