# School-Ai

Django (Python) school-management + AI educational platform. Persian/RTL UI (`fa-ir`, Asia/Tehran). Single Django project (`config`) with apps: `accounts`, `schools`, `imports`, `ai_engine`, `games`, `communications`.

## Cursor Cloud specific instructions

### Services
- **Web app (required):** `python manage.py runserver 0.0.0.0:8000`. Runs under ASGI/Daphne automatically (`daphne` is first in `INSTALLED_APPS`), so it serves both HTTP and WebSockets. DB is committed SQLite (`db.sqlite3`); migrations are already applied.
- **Redis (required as configured):** `.env` ships with `USE_REDIS=True`, so Redis must be listening on `127.0.0.1:6379` before starting the server, otherwise cache + Channels (real-time notifications) calls fail. `redis-server` is installed via apt but there is no systemd here — start it manually (e.g. `redis-server` in a background/tmux session). To run without Redis, set `USE_REDIS=False` (falls back to in-memory channel layer + locmem cache).
- **Celery (optional):** `celery -A config worker` for async textbook PDF → AI extraction. Not needed for normal use: `.env` has `CELERY_USE_FOR_EXTRACTION=false`, and `TEXTBOOK_EXTRACT_SYNC=True` makes extraction run in-request. Requires Redis if used.
- **External AI/LLM (optional):** `ai_engine` calls an LLM provider. `AI_API_KEY` is empty by default; AI question-extraction is the only feature unavailable without a key (or use browser-side Puter mode). Rest of the product works without it.

### Auth / demo data
- Login is national-ID based. Run `python manage.py setup_demo` to (re)create a demo school + superuser admin.
- Demo admin: username/national id `1234567891`, password `1234567891`. For all demo users the password equals their 10-digit national id.

### Lint / test / build
- No automated tests exist (the `tests.py` files are Django boilerplate) and no linter/formatter is configured. Use `python manage.py check` as the basic sanity check. There is no separate build step for this Django app.

### Gotchas
- pip user scripts install to `~/.local/bin`, which is not on `PATH`; invoke tools via `python manage.py ...` / `python -m ...`.
