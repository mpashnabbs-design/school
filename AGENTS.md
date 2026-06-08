# AGENTS.md

## Cursor Cloud specific instructions

School-Ai is a single Django 5+ monolith (Persian/RTL school management app) with ASGI/WebSockets via Daphne and Channels.

### Services

| Service | Required | Notes |
|---------|----------|-------|
| **Redis** | Yes (default `USE_REDIS=True` in `.env`) | Cache, WebSocket channel layer, Celery broker. `docker-compose.yml` only runs Redis; if Docker is unavailable, use `redis-server --daemonize yes` after `apt install redis-server`. |
| **Django (Daphne)** | Yes | `python manage.py runserver` serves ASGI + WebSockets when Daphne is first in `INSTALLED_APPS`. |
| **Celery worker** | No | Textbook extraction uses background threads by default (`CELERY_USE_FOR_EXTRACTION=false`). |
| **SQLite** | Yes | Embedded; created by `python manage.py migrate`. |

Set `USE_REDIS=False` in `.env` for single-process dev without Redis (in-memory cache/channels only).

### Dev commands

```bash
# Activate venv (created during initial setup)
source .venv/bin/activate

# First-time / after schema changes
python manage.py migrate
python manage.py setup_demo   # optional demo school + admin user

# Run dev server
python manage.py runserver 0.0.0.0:8000
```

App URL: `http://localhost:8000`

**Demo login** (after `setup_demo`): username `مدیر_سیستم_1234567891`, password `1234567891` (national ID).

### Lint / test

No dedicated linter config in the repo. Use:

- `python manage.py check` — Django system checks
- `python manage.py test` — test runner (placeholder test modules; may report 0 tests)

### External dependencies

- **AI extraction** requires `AI_API_KEY` in `.env` (OpenRouter/ApiFreeLLM/OpenAI) or browser Puter mode; not needed for login, dashboards, imports, or games.
- Frontend assets (DaisyUI, Tailwind, fonts) load from CDNs at runtime.

### Gotchas

- `python3-venv` must be installed to create `.venv` (`apt install python3.12-venv`).
- Redis systemd auto-start may be blocked in some containers; start Redis manually if `redis-cli ping` fails.
- `REDIS_PROTOCOL=2` in `.env` is required for older Redis clients/servers.
