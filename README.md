# School-Ai

School-Ai is a Django application for school user management, textbook PDF
question extraction, teacher question review, and classroom math games.

## Local setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d redis
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Useful background services:

```bash
# Optional: process textbook extraction through Celery when a worker is reachable.
celery -A config worker -l info

# Optional: run ASGI/WebSocket traffic with Daphne.
daphne config.asgi:application
```

Keep secrets in `.env` and do not commit real API keys. The app loads `.env` in
`config/settings.py`.

## Important environment settings

| Setting | Default | Purpose |
| --- | --- | --- |
| `DEBUG` | `True` | Local development toggle. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated Django hosts. |
| `USE_REDIS` | `True` | Uses Redis for Channels and Django cache; `False` uses in-memory backends. |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Channels/cache Redis URL. |
| `REDIS_PROTOCOL` | `2` | Forces RESP2 for older Redis/Memurai compatibility. |
| `CELERY_BROKER_URL` | `redis://127.0.0.1:6379/1` | Celery broker. |
| `CELERY_USE_FOR_EXTRACTION` | unset | `true` uses Celery only when a worker responds; `false` forces thread fallback. |
| `TEXTBOOK_EXTRACT_SYNC` | `False` | `true` runs extraction in the request, useful for debugging. |
| `TEXTBOOK_PDF_MAX_MB` | `100` | Upload and request memory limit for textbook PDFs. |
| `AI_PROVIDER` | `apifreellm` | `apifreellm`, `openrouter`, `openai`, or `puter`. |
| `AI_API_KEY` | empty | Required for keyed providers and server-side Puter. |
| `AI_PUTER_BROWSER` | `true` | With `AI_PROVIDER=puter` and no `AI_API_KEY`, extraction runs in the browser through Puter.js. |
| `AI_BACKUP_CHAIN` / `AI_BACKUP_N_*` | empty | Optional extractor failover providers. |
| `AI_VALIDATION_ENABLED` | `true` | Runs a second AI pass to reject invented or wrong questions. |
| `AI_VALIDATION_FALLBACK` | `true` | Saves validator-rejected candidates as unverified pending questions for teacher review. |

## AI textbook extraction and question lifecycle

This is the main AI workflow under `/textbooks/`. It is implemented by:

- Routes: `ai_engine/urls.py`
- Views: `ai_engine/views.py`
- Models: `ai_engine/models.py`
- Dispatch/recovery: `ai_engine/services/extraction.py`
- Pipeline: `ai_engine/services/textbook_pipeline.py`
- AI providers/failover: `ai_engine/services/llm.py` and
  `ai_engine/services/ai_providers.py`
- Puter browser mode: `ai_engine/services/puter_browser.py` and
  `static/js/puter_extract.js`
- Saved question rows: `ai_engine/services/question_sync.py`

### Intent and constraints

Extraction is designed to digitize math exercises that already exist in a PDF.
The extractor prompt tells the AI to copy only source exercises, and game
question generation without a textbook PDF is disabled in
`ai_engine/services/questions.py`.

Important constraints:

- PDFs must contain selectable text. The parser uses PyMuPDF
  `page.get_text("text")`; scanned PDFs without OCR usually fail with "not
  enough text".
- Extraction reads a selected excerpt of up to 12,000 characters for AI prompts.
- The extraction form accepts 1 to 50 requested questions and target difficulty
  1 to 3.
- Re-extraction replaces existing `ExtractedQuestion` rows for the source
  textbook because `sync_questions_from_json()` deletes all current rows before
  creating new pending rows.
- Figure extraction is best effort. Failures while attaching figure images are
  swallowed, so successful text extraction can still finish without figures.

### Data model and states

`Textbook` stores the PDF, extracted text, raw AI JSON, question count, Celery
task id, and status. `ExtractedQuestion` stores teacher-reviewable rows with
`pending`, `approved`, or `rejected` status.

Textbook statuses:

1. `uploaded` - PDF exists and can be extracted.
2. `extracting` - background, sync, or browser extraction is running.
3. `pending_review` - extracted questions were saved and need teacher review.
4. `approved` - teacher finalized at least one approved question.
5. `failed` - extraction failed or was marked stale.
6. `ready` - legacy alias treated like `pending_review`.

Teachers can create games once a textbook source has at least one approved
question and is `pending_review`, `ready`, or `approved`.

### Archive and teacher copies

School archive textbooks are shared source records. When a teacher adopts an
archive book, `adopt_textbook_from_archive()` creates a teacher copy with
`archive_source` pointing at the archive record. The copy does not duplicate the
PDF or question rows; `Textbook.content_source` resolves reads and extraction
back to the archive source.

Operational implications:

- Extract an archive textbook once; all teacher copies read the source
  questions.
- Source status and question counts are synced to teacher copies after
  extraction success or failure.
- Re-extracting an archive source replaces the shared question set for every
  adopted teacher copy.

### Runtime modes

The extraction button first validates AI availability with
`is_ai_configured()`, stores requested count/difficulty, then chooses one mode:

| Mode | How to enable | Behavior |
| --- | --- | --- |
| Browser Puter | `AI_PROVIDER=puter`, no `AI_API_KEY`, `AI_PUTER_BROWSER` not false | Server extracts PDF text and renders `/textbooks/<id>/extract/puter/`; Puter.js calls AI in the browser and posts approved/rejected rows back to Django. |
| Synchronous | `TEXTBOOK_EXTRACT_SYNC=True` | The request calls `process_textbook()` directly and returns after completion/failure. Best for debugging. |
| Celery | Worker responds and `CELERY_USE_FOR_EXTRACTION` is not false | Enqueues `ai.process_textbook` and stores `celery_task_id`. |
| Background thread | Celery disabled, unavailable, or enqueue fails | Starts a daemon thread in the web process. This avoids blocking but depends on the web process staying alive. |

If a Celery task remains pending for at least 90 seconds, the recovery path can
fall back to a thread. If a textbook remains `extracting` for more than 10
minutes, page refresh/list/detail views mark it `failed` with a stale-extraction
message.

### Pipeline

Server-side extraction follows this sequence:

1. `extract_text_from_pdf()` reads selectable PDF text.
2. `extract_questions_from_text()` asks the configured extractor AI for JSON
   rows copied from the PDF. Empty extraction triggers one stricter retry.
3. `validate_extracted_questions()` optionally asks a validator AI to approve or
   reject candidates.
4. `finalize_validation_result()` keeps approved rows. If all rows are rejected
   and fallback is enabled, it saves unverified pending rows with validation
   notes so the teacher can decide manually.
5. `save_extraction_results()` stores truncated extracted text, raw approved and
   rejected JSON, creates `ExtractedQuestion` rows, tries to attach figures,
   sets status to `pending_review`, syncs archive copies, and sends a
   notification.

Browser Puter mode performs the AI calls in `static/js/puter_extract.js` and
then posts the same approved/rejected payload to `textbook_extract_puter_save`.

### Teacher workflow

1. Upload a PDF at `/textbooks/`, or upload/adopt a shared PDF at
   `/textbooks/archive/`.
2. Open the textbook detail page and choose requested question count and target
   difficulty.
3. Start extraction. For browser Puter mode, keep the browser tab open until the
   save completes.
4. Review the saved questions on the textbook page or in `/textbooks/questions/`.
   Teachers can approve, reject, edit, bulk approve, bulk reject, or delete rows.
5. Finalize the textbook once at least one question is approved.
6. Use the game creation flow to build a game from approved textbook questions.

Editing a rejected question moves it back to pending review. Bulk actions in the
question bank operate only on questions visible to the current user.

### Troubleshooting

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| "not enough text" or no questions | PDF is scanned or has too little selectable text | Open the PDF and confirm text selection works, or OCR the file before upload. |
| Extraction stays `extracting` | Celery worker is not consuming, web thread died, or AI call is hung | Refresh detail/list after 90 seconds to trigger Celery pending recovery; after 10 minutes the app marks it failed so extraction can be retried. |
| `AI_API_KEY`/AI unavailable message | Keyed provider has no key, or Puter browser mode is not active | For browser mode use `AI_PROVIDER=puter` with empty `AI_API_KEY`; for server mode set a valid key or use `apifreellm`. |
| Rate limits or provider outages | Primary AI returned 429/5xx/timeout/connectivity errors | Configure `AI_BACKUP_CHAIN` or `AI_BACKUP_1_PROVIDER` etc. Failover only happens for retryable provider errors. |
| Extracted questions disappeared after retry | Re-extraction replaced existing rows | Warn teachers before re-extracting a reviewed textbook or archive source. |
| All questions are unverified with validation notes | Validator rejected everything and fallback is enabled | Review each row manually; disable `AI_VALIDATION_FALLBACK` if this should fail extraction instead. |
| Server extraction fails with an attribute error around validator provider | Current server validation path references provider metadata before the fallback handler | Set `AI_VALIDATION_ENABLED=false` for server-side extraction or use Puter browser mode until the validator path is fixed. |
| Archive teachers see changed questions | Archive source was re-extracted | Archive copies read the source question set; changes are shared by design. |
| No figure images attached | Figure detection is best effort or the PDF layout did not match anchors | Text questions remain valid; inspect `pdf_figures.py` only if figures are required for the exercise. |

## Common developer commands

```bash
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

Use `TEXTBOOK_EXTRACT_SYNC=True` while debugging extraction locally so stack
traces appear in the request process instead of a worker or background thread.
