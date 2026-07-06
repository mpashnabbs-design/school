# School-Ai

School-Ai is a Persian-language Django school platform for managing school
users, importing rosters, extracting textbook questions with AI, and publishing
student games from approved questions.

The checked-in application is a Django project (`config/`) with these apps:

| App | Purpose |
| --- | --- |
| `accounts` | Custom user model, national-ID login, role dashboards, credential sync |
| `schools` | School, grade, classroom, field, and teacher-assignment models |
| `imports` | Excel imports for students, staff, and parents |
| `communications` | Parent-to-teacher comments and WebSocket notifications |
| `ai_engine` | Textbook PDF upload, question extraction, review, archive, and question bank |
| `games` | Teacher-created games, published student play, and game JSON APIs |

## Local setup

Requirements are listed in `requirements.txt`. SQLite is the default database.
Redis is used for cache, Channels, and the default Celery broker; the
`docker-compose.yml` file starts Redis only.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

docker compose up -d
python manage.py migrate
python manage.py setup_demo
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

`setup_demo` creates a sample elementary school by default. Use
`python manage.py setup_demo --type high_school` for a high-school structure.
The command prints that demo passwords are the users' 10-digit national IDs.

For HTTP-only development, `python manage.py runserver` can start the site, but
notification WebSockets are configured through ASGI/Channels and should be
tested with Daphne or another ASGI server.

## Environment configuration

`config/settings.py` loads environment variables from `.env` with
`python-dotenv`. `.env` is intentionally gitignored.

| Variable | Default | Notes |
| --- | --- | --- |
| `SECRET_KEY` | Development key | Set a unique value outside local development. |
| `DEBUG` | `True` | Set to `False` in deployed environments. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated Django host allowlist. |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Cache and Channels Redis URL. |
| `REDIS_PROTOCOL` | `2` | RESP protocol passed to Redis clients; useful for older Redis/Memurai. |
| `USE_REDIS` | `True` | `False` switches cache and Channels to in-memory backends for local checks. |
| `CELERY_BROKER_URL` | `redis://127.0.0.1:6379/1` | Celery broker URL. |
| `CELERY_RESULT_BACKEND` | `django-db` | Uses `django_celery_results`; run migrations first. |
| `CELERY_WORKER_POOL` | `prefork` on Linux, `solo` on Windows | Windows defaults avoid prefork/spawn issues. |
| `CELERY_WORKER_CONCURRENCY` | `4` on Linux, `1` on Windows | Worker process/thread concurrency. |
| `CELERY_USE_FOR_EXTRACTION` | Auto-detected | Enables Celery textbook extraction when a worker is available. |
| `TEXTBOOK_EXTRACT_SYNC` | `False` | `True` runs extraction inside the request path. |
| `TEXTBOOK_PDF_MAX_MB` | `100` | Upload and in-memory request limit for textbook PDFs. |
| `AI_PROVIDER` | `apifreellm` | One of `apifreellm`, `openrouter`, `openai`, or `puter`. |
| `AI_API_KEY` | Empty | Required for server-side providers. Browser Puter mode can run without it. |
| `AI_BASE_URL` / `AI_MODEL` | Provider-specific | Override the provider defaults from `config/settings.py`. |
| `AI_TIMEOUT` | `120` | Server-side AI request timeout in seconds. |
| `AI_OPENROUTER_REFERER` / `AI_OPENROUTER_TITLE` | Localhost / `School-Ai` | Headers used with OpenRouter. |
| `AI_VALIDATION_ENABLED` | `true` | Enables optional second-pass question validation. |
| `AI_VALIDATION_FALLBACK` | `true` | Falls back when validation-specific config is incomplete. |
| `AI_VALIDATOR_*` | Empty | Optional provider, key, base URL, model, and timeout for validation. |

AI provider fallback can be configured either as a compact chain:

```env
AI_BACKUP_CHAIN=apifreellm|||;openrouter|api-key||model-name
```

or as numbered variables up to `AI_BACKUP_5_*`:

```env
AI_BACKUP_1_PROVIDER=openrouter
AI_BACKUP_1_API_KEY=...
AI_BACKUP_1_BASE_URL=https://openrouter.ai/api/v1
AI_BACKUP_1_MODEL=cognitivecomputations/dolphin-mistral-24b-venice-edition:free
AI_BACKUP_1_TIMEOUT=120
```

When `AI_PROVIDER=puter`, browser extraction can use Puter.js through
`/textbooks/<id>/extract/puter/`. That mode depends on loading
`https://js.puter.com/v2/` in the browser.

## Runtime processes

Start Redis before using features that rely on cache, Celery, or WebSockets:

```bash
docker compose up -d
```

Run the ASGI web process:

```bash
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

Run a Celery worker when you want textbook extraction to use Celery instead of
the built-in thread fallback:

```bash
celery -A config worker -l info
```

`ai_engine.services.extraction.start_textbook_extraction` chooses the execution
mode:

1. `TEXTBOOK_EXTRACT_SYNC=True` runs extraction synchronously.
2. If Celery extraction is enabled and a worker is usable, it enqueues
   `ai.process_textbook`.
3. Otherwise it starts a daemon background thread.

If a Celery extraction remains pending for 90 seconds,
`recover_stuck_extraction` clears the Celery task ID and falls back to a thread.

For lightweight settings validation without Redis:

```bash
USE_REDIS=False python manage.py check
```

## Authentication and credentials

Users authenticate through `accounts.backends.SchoolAiAuthBackend` and the
national-ID login form. Roles are defined in `accounts.models.UserRole`:

- `admin`
- `assistant`
- `teacher`
- `student`
- `parent`

Credential conventions are centralized in `accounts/credentials.py`:

| Role/source | Username | Initial password |
| --- | --- | --- |
| Admin imported with staff helper | Normalized `first_last_nationalid` | National ID |
| Assistant / teacher | National ID | National ID |
| Student | National ID | National ID |
| Parent | Child national ID plus grade level | Same as username |

Use these management commands after changing imported data or credential rules:

```bash
python manage.py sync_users
python manage.py sync_parents
```

## Excel import workflow

The import view is mounted at `/imports/users/`. Permissions are scoped by the
actor in `imports/permissions.py`, and parsing/upserts happen in
`imports/services.py`.

Supported sheet names and required columns:

| Sheet | Required columns | Extra constraints |
| --- | --- | --- |
| `دانش‌آموزان` | `نام`, `نام خانوادگی`, `کد ملی`, `پایه` | Elementary schools require `کلاس`; high schools require `رشته`. |
| `پرسنل` | `نام`, `نام خانوادگی`, `کد ملی`, `نقش` | Role accepts `مدیر`/`admin`, `معاون`/`assistant`, `معلم`/`teacher`. |
| `والدین` | `کد ملی فرزند`, `نام والد (اختیاری)` | The student must already exist in the actor's school scope. |

If an uploaded workbook has one unrecognized sheet and no matched import work
was performed, the service treats that single sheet as a student sheet.
National IDs are normalized to ASCII digits and must pass the checksum
validation in `accounts/credentials.py`.

## Textbook and AI question workflow

Routes are mounted under `/textbooks/` from `ai_engine/urls.py`.

1. A teacher uploads a PDF from `/textbooks/`.
2. Extraction starts through `/textbooks/<id>/extract/` for server providers or
   `/textbooks/<id>/extract/puter/` for browser Puter mode.
3. Extracted questions are reviewed, edited, approved, rejected, or bulk
   approved from the textbook detail routes.
4. `/textbooks/<id>/finalize/` finalizes approved questions.
5. `/textbooks/archive/` exposes school archive copies, and
   `/textbooks/archive/<id>/adopt/` adopts an archived textbook.
6. `/textbooks/questions/` is the cross-textbook question bank.

Uploaded textbooks are stored under `media/textbooks/`. Extracted figures are
stored under `media/questions/figures/`.

## Games workflow and APIs

Routes are mounted under `/games/` from `games/urls.py`.

1. Teachers create a game from a textbook at `/games/create/<textbook_id>/`.
   The source textbook must have approved questions.
2. Teachers publish from `/games/<id>/publish/`, which also pushes
   notifications to students.
3. Students play at `/games/<id>/play/`.
4. Teachers review attempts at `/games/<id>/attempts/<attempt_id>/`.

Session-authenticated JSON APIs support the browser game client:

| Endpoint | Purpose |
| --- | --- |
| `GET /games/api/<id>/play/` | Fetch playable game state. |
| `POST /games/api/<id>/hint/` | Request a hint for the current attempt. |
| `POST /games/api/<id>/submit/` | Submit answers and score the attempt. |

Game figure assets are stored under `media/games/figures/`.

## Notifications

Authenticated users connect to `ws/notifications/`, routed by
`communications/routing.py`. The consumer subscribes each user to a `user_<id>`
group. `communications/notify.py` sends messages to those groups; extraction
completion and game publication use this helper. The browser client lives in
`static/js/notifications.js` and expects `window.SCHOOL_AI_USER_ID` from the
base template.

## Route map

```text
/                         -> role-aware home redirect
/admin/                   -> Django admin with Unfold
/accounts/                -> login, logout, and role dashboards
/imports/users/           -> Excel roster import
/communications/comment/  -> parent comment workflow
/textbooks/               -> textbook extraction, review, archive, question bank
/games/                   -> game CRUD, publish, play, and APIs
ws/notifications/         -> authenticated WebSocket notifications
```

## Common troubleshooting

- **Redis connection errors during local checks:** run
  `docker compose up -d`, or use `USE_REDIS=False python manage.py check` when
  Redis-backed cache and Channels are not part of the test.
- **WebSocket notifications do not arrive:** run the app with Daphne/ASGI and
  keep Redis enabled. `runserver` is useful for simple HTTP checks, but the
  dedicated Daphne command is the closer match for the configured Channels
  path.
- **Textbook extraction never finishes:** start a Celery worker or leave
  Celery extraction disabled so the app uses the thread fallback. Pending
  Celery tasks fall back after 90 seconds when recovery is invoked.
- **AI extraction reports missing configuration:** set `AI_PROVIDER` and the
  provider-specific key/base/model values, or use Puter browser extraction for
  the browser-based flow.
- **Excel import rejects rows:** verify the sheet names, required Persian
  column headers, national-ID checksum, and whether the importing user is scoped
  to the target school/class/field.
