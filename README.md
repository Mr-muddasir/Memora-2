# Memora

Memora is an **Android-only, English-only** Flutter mobile app paired with a **FastAPI** backend. It helps Patients keep and find personal and care information (notes, voice notes, photos, consultation transcripts, health readings, reminders), and lets linked Doctors and Caretakers support them under strict role and care-link access controls.

> **Safety promise:** Memora never diagnoses, never gives medical advice, never labels readings as normal/high/low, and shows the source for every AI-generated result.

## Repository layout

```
.
├─ backend/                 FastAPI + Python 3.12 backend (uv, ruff, mypy --strict, pytest)
│  ├─ app/
│  │  ├─ config.py          Typed Settings (fails fast on missing/unsafe env vars)
│  │  ├─ main.py            FastAPI app factory (lifespan, middleware, error handlers)
│  │  ├─ domain/            Enums, errors, access policy table (Table 2.2), link state machine
│  │  ├─ services/          Business logic (AccessService, ...)
│  │  ├─ repositories/      Owner-scoped MongoDB base class, Postgres/Mongo/Redis clients
│  │  ├─ routers/           Thin HTTP routes (/health, /ready, ...)
│  │  ├─ ai/                AI protocol interfaces and swappable adapters
│  │  ├─ jobs/              Background worker tasks
│  │  └─ common/            Logging (content scrubbing), JWT verification, rate limits, pagination
│  ├─ alembic/              Async Postgres + pgvector migrations
│  └─ tests/                Unit, integration, E2E and eval tests
├─ mobile/                  Flutter (Android, Material 3, Riverpod, go_router, SVG assets)
│  ├─ assets/               34 SVG icons, 10 light/dark illustrations, brand marks
│  └─ lib/
│     ├─ core/              Theme tokens, responsive layout, AppIcon/Illustration, shared widgets,
│     │                     sealed AppFailure, Dio client, secure token storage, role router
│     └─ features/          Feature-first modules (gallery, m1_auth..m10_dashboard)
├─ tools/                   SVG generator and dark-theme converter (`make_dark_svgs.py`)
├─ docs/                    DECISIONS.md, SECURITY.md, TRACEABILITY.md, EVALUATION.md
├─ docker-compose.yml       Local stack (Postgres+pgvector, MongoDB, Redis, API)
└─ .env.example             Every configuration key with safe dummy values
```

## Quick start (local)

1. Copy `.env.example` to `.env` and fill in values (never commit `.env`).
2. Start local backing services with Docker:
   ```bash
   docker compose up -d postgres mongo redis
   ```
3. Run backend checks and tests (requires [uv](https://docs.astral.sh/uv/)):
   ```bash
   cd backend
   uv sync
   uv run alembic upgrade head
   uv run ruff check app tests
   uv run mypy app tests
   uv run lint-imports
   uv run pytest --cov=app
   ```
4. Run the API locally:
   ```bash
   cd backend
   uv run uvicorn app.main:create_app --factory --reload
   ```
5. Run Flutter checks and tests (requires Flutter stable):
   ```bash
   cd mobile
   flutter pub get
   flutter analyze
   flutter test
   ```
   In debug builds, open the **Design Gallery** from the landing screen to inspect all colours, typography, shared components, 34 icons, 10 illustrations, and brand marks in light and dark mode.

## Regenerating dark SVG illustrations

After editing any SVG in `mobile/assets/illustrations/`:
```bash
python tools/make_dark_svgs.py
```
