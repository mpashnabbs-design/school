# School-Ai

School-Ai is a Django application for school user management, PDF-backed AI
question extraction, and math games built from teacher-approved textbook
questions.

This README is the engineering runbook for the repository. It documents behavior
verified from source code; when behavior changes, update the cited files and this
document together.

## Stack at a glance

- Django 5+ with SQLite by default (`config/settings.py`).
- ASGI via Daphne and Channels for WebSocket notifications.
- Redis for cache, Channels, and the Celery broker (`docker-compose.yml` only
  starts Redis; it does not run the Django app).
- Celery for optional background textbook extraction.
- Django REST Framework session-authenticated APIs for games.
- PyMuPDF for PDF text extraction and `httpx` for AI provider calls.

Primary apps:

| App | Responsibility | Key files |
| --- | --- | --- |
| `accounts` | Custom user model, role dashboards, credential rules, access helpers | `accounts/models.py`, `accounts/backends.py`, `accounts/access.py` |
| `schools` | School type, grade/class/field structure, teacher assignments | `schools/models.py`, `schools/services/teacher_assign.py` |
| `imports` | Excel-based bulk user onboarding | `imports/services.py`, `imports/permissions.py` |
| `communications` | Parent comments and WebSocket notifications | `communications/consumers.py`, `communications/notify.py` |
| `ai_engine` | Textbook upload, PDF extraction, AI question generation/review | `ai_engine/views.py`, `ai_engine/services/*` |
| `games` | Teacher game creation, student play, REST play/submit APIs | `games/views.py`, `games/api_views.py`, `games/services/*` |

## Local development

Create a Python environment and install dependencies:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Start Redis when `USE_REDIS=True` (the default):

```bash
docker compose up -d redis
```

Bootstrap the database:

```bash
python manage.py migrate
python manage.py setup_demo
```

For a high-school demo structure instead of the default elementary structure:

```bash
python manage.py setup_demo --type high_school
```

Run the ASGI app so WebSocket notifications work:

```bash
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

Optional Celery worker for extraction:

```bash
celery -A config worker -l info
```

Useful maintenance command:

```bash
python manage.py sync_users
```

`sync_users` repairs student, teacher, assistant, and parent credentials using
the credential rules in `accounts/user_auth.py` and `accounts/parent_auth.py`.

## Environment variables

The app reads `.env` through `python-dotenv` in `config/settings.py`.

| Variable | Default | Notes |
| --- | --- | --- |
| `SECRET_KEY` | development fallback | Set in real deployments. |
| `DEBUG` | `True` | Enables local static/media serving. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated. |
| `USE_REDIS` | `True` | Set `False` to use in-memory Channels/cache for simple local checks. |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Cache and Channels. |
| `REDIS_PROTOCOL` | `2` | Keeps Redis/Memurai compatibility where RESP3 is unavailable. |
| `CELERY_BROKER_URL` | `redis://127.0.0.1:6379/1` | Broker uses a different Redis DB from cache/Channels. |
| `CELERY_RESULT_BACKEND` | `django-db` | Requires `django_celery_results` migrations. |
| `CELERY_WORKER_POOL` | `prefork` on Unix, `solo` on Windows | Windows cannot use the default prefork path reliably. |
| `CELERY_WORKER_CONCURRENCY` | `4` on Unix, `1` on Windows | Tune with the worker pool. |
| `CELERY_USE_FOR_EXTRACTION` | auto | Force Celery extraction with `true`, disable with `false`. |
| `AI_PROVIDER` | `apifreellm` | Supported values: `apifreellm`, `openrouter`, `openai`, `puter`. |
| `AI_API_KEY` | empty | Required for keyed providers and server-side Puter. |
| `AI_BASE_URL` | provider-specific | Override provider API base URL. |
| `AI_MODEL` | provider-specific | Override model name. |
| `AI_TIMEOUT` | `120` | Seconds for AI calls. |
| `AI_BACKUP_CHAIN` / `AI_BACKUP_1_*` | empty | Optional failover provider chain. |
| `AI_VALIDATION_ENABLED` | `true` | Runs a second-pass validator when configured. |
| `AI_VALIDATION_FALLBACK` | `true` | Saves unverified questions for manual review if validation rejects all. |
| `AI_VALIDATOR_*` | empty | Optional separate provider/key/model/timeout for validation. |
| `AI_PUTER_BROWSER` | `true` | Browser Puter mode is used only with `AI_PROVIDER=puter` and no `AI_API_KEY`. |
| `TEXTBOOK_PDF_MAX_MB` | `100` | Upload and request memory limit for PDFs. |
| `TEXTBOOK_EXTRACT_SYNC` | `False` | Blocks the request and runs extraction inline when `true`. |

## URL map

`config/urls.py` mounts the main subsystems:

| Path | Subsystem |
| --- | --- |
| `/` and `/accounts/` | Login and role dashboards |
| `/imports/` | Excel user import |
| `/communications/` | Parent/teacher comments |
| `/textbooks/` | Textbook upload, archive, extraction, review, question bank |
| `/games/` | Game management, student play, game REST APIs |
| `/admin/` | Django admin |
| `/ws/notifications/` | User notification WebSocket from `communications/routing.py` |

## Roles, credentials, and access scope

Roles are defined in `accounts/models.py`: `admin`, `assistant`, `teacher`,
`student`, and `parent`.

Login is handled by `accounts/backends.py`. The backend accepts username or
national ID and normalizes Persian/ASCII digits before checking credentials.

Credential rules:

- Students, teachers, and assistants use normalized national ID as both username
  and password (`accounts/credentials.py`, `accounts/user_auth.py`).
- Import-created admins use a normalized `first_last_nationalid` username and
  the national ID as password.
- Parents use a username/password derived from child national ID plus grade
  level (`accounts/credentials.py`, `accounts/parent_auth.py`). Parent accounts
  are not assigned to a school directly; access comes through linked children.

Access helpers live in `accounts/access.py`:

- Teachers see students only through assigned classroom, study field, or grade.
- Admins and assistants are scoped to their school.
- Superusers are treated as admins; if a superuser has no school, the first
  school by ID is used as a fallback.

## Textbook extraction workflow

Textbook URLs are in `ai_engine/urls.py` under `/textbooks/`. Status values are
defined by `TextbookStatus` in `ai_engine/models.py`:

`uploaded -> extracting -> pending_review -> approved`

Failures move the textbook to `failed`. The legacy `ready` status is treated as
review-ready in model helpers.

Extraction is intentionally PDF-backed. The Celery task
`ai.generate_game_questions` is marked disabled by source comments and delegates
to a service that enforces the rule that game questions must come from uploaded
PDF text.

Pipeline (`ai_engine/services/textbook_pipeline.py`):

1. Extract text from the uploaded PDF with PyMuPDF
   (`ai_engine/services/pdf.py`).
2. Select an excerpt for AI (`ai_engine/services/text_selection.py`).
3. Generate candidate questions with the configured AI provider
   (`ai_engine/services/questions.py`, `ai_engine/services/llm.py`).
4. Optionally validate candidates with a second AI pass
   (`ai_engine/services/validation.py`).
5. Save `ExtractedQuestion` rows and notify the teacher
   (`ai_engine/services/extraction_save.py`, `communications/notify.py`).

Execution modes (`ai_engine/services/extraction.py` and
`ai_engine/services/ai_check.py`):

- `TEXTBOOK_EXTRACT_SYNC=True`: run inline in the HTTP request.
- Puter browser mode: when `AI_PROVIDER=puter`, `AI_API_KEY` is empty, and
  `AI_PUTER_BROWSER` is not disabled, the user is redirected to browser-side
  extraction endpoints.
- Celery: used when a worker responds to ping and the platform/settings allow
  it.
- Thread fallback: used when Celery is unavailable or enqueue fails.

Operational constraints:

- PDFs must contain extractable text; scan-only files are likely to fail or
  produce no questions.
- If a Celery task remains `PENDING` for at least 90 seconds, the app clears the
  task ID and retries extraction in a background thread.
- If a textbook stays `extracting` for more than 10 minutes, model helpers treat
  it as stale and allow extraction to be retried.
- If validation rejects all questions and `AI_VALIDATION_FALLBACK=true`, the
  rejected questions are saved as unverified for teacher review.

### Archive and adoption

`Textbook.content_source` means a teacher copy can point at an archive textbook
via `archive_source`. The archive record owns the PDF and extracted questions;
teacher copies carry assignment metadata for classroom/field targeting. Use
`content_source` when reading PDF/question content.

## Games workflow and API

Teachers create games from approved textbook questions through `/games/create/<textbook_pk>/`.
`games/services/game_builder.py` snapshots approved `ExtractedQuestion` rows
into `GameQuestion` rows, so answer data remains server-side.

Themes from `games/models.py`:

- `quiz`
- `market`
- `space`

Students only see published games matching their school plus classroom, study
field, or grade fallback rules (`games/permissions.py`).

REST APIs are session-authenticated and CSRF-protected by Django REST Framework
settings in `config/settings.py`. The browser client in `static/js/games/play.js`
sends same-origin credentials and `X-CSRFToken`.

| Method | Path | Allowed users | Purpose |
| --- | --- | --- | --- |
| `GET` | `/games/api/<pk>/play/` | Published target students; teachers/admins for preview | Returns game metadata and questions without answers. |
| `POST` | `/games/api/<pk>/hint/` | Students | Returns an AI/static hint for one question. |
| `POST` | `/games/api/<pk>/submit/` | Students | Scores answers, stores a `GameAttempt`, and returns per-question results. |

Submit request example:

```json
{
  "answers": {"12": "42"},
  "hints_used": {"12": 1}
}
```

Submit response shape:

```json
{
  "score": 100,
  "correct_count": 1,
  "total_questions": 1,
  "hints_total": 1,
  "results": [
    {
      "question_id": 12,
      "question_text": "Question text",
      "topic": "Math",
      "given": "42",
      "correct": true,
      "expected": "",
      "hints_used": 1
    }
  ],
  "attempt_id": 7
}
```

Wrong answers include `expected`; correct answers return an empty `expected`
string. Answer comparison normalizes strings, digit forms, spaces, and commas in
`games/services/scoring.py`.

## Excel imports

`imports/services.py` supports a workbook with sheets for students, staff, and
parents. Column names are Persian and validated in source constants. Important
rules:

- Student rows require first name, last name, national ID, and grade.
- Elementary schools require a class column; high schools require a study-field
  column.
- Staff rows require first name, last name, national ID, and role.
- Parent rows link to an existing/imported student by child national ID.
- Teachers importing students are limited to their assigned class/field/grade.

After large imports, run `python manage.py sync_users` if credentials need to be
re-derived from the current rules.

## Troubleshooting

### `manage.py check` or local pages fail because Redis is unavailable

Either start Redis with `docker compose up -d redis` or set `USE_REDIS=False` for
local checks that do not need cross-process WebSockets/cache.

### WebSocket notifications do not arrive

Run the ASGI app with Daphne (`config.asgi:application`). Plain WSGI will not
serve `/ws/notifications/`.

### Extraction never finishes

Check the textbook status and `celery_task_id`. Celery is optional: the app can
fall back to a background thread, and stale extraction can be retried. For local
debugging, set `TEXTBOOK_EXTRACT_SYNC=True` to run the same pipeline inline and
surface exceptions in the request.

### Windows Redis/Celery issues

The settings default `REDIS_PROTOCOL=2` for older Redis-compatible servers and
use Celery `solo` pool on Windows. By default, Windows extraction avoids Celery
unless `CELERY_USE_FOR_EXTRACTION=true`.

### AI provider configuration errors

`apifreellm` is the default provider. Keyed providers require `AI_API_KEY`.
Puter browser mode only applies when `AI_PROVIDER=puter`, `AI_API_KEY` is empty,
and `AI_PUTER_BROWSER` is enabled.
