# AI Teacher Admin — Backend (Django REST Framework)

REST API for the Next.js admin panel in the parent folder.

## Quick start (Windows / PowerShell)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env            # optional, defaults work for local dev
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_demo          # demo data (same as frontend mocks)
.venv\Scripts\python.exe manage.py createsuperuser    # for /admin and JWT login
.venv\Scripts\python.exe manage.py runserver
```

- API root: http://127.0.0.1:8000/api/
- Swagger docs (try every endpoint): http://127.0.0.1:8000/api/docs/
- Django admin: http://127.0.0.1:8000/admin/

Run tests: `.venv\Scripts\python.exe manage.py test`

## Project layout

| App | What it owns |
|---|---|
| `schools` | Schools, Classes, Teachers, Students |
| `curriculum` | Subjects, Lessons, CSV lesson import |
| `knowledge` | Uploaded lesson materials, text chunks, Qdrant collections |
| `ai_services` | Mistral / Qwen (LLMs) and voice models, health checks, test prompts |
| `dashboard` | Dashboard summary + reports, `seed_demo` command |
| `common` | Shared base model, status enums, HTTP helper, permission |
| `config` | Settings and root URLs |

## Endpoints

All list endpoints support `?search=`, `?ordering=`, field filters (e.g. `?status=Active&school=1`) and `?page=`.

| Method | Path | Purpose |
|---|---|---|
| CRUD | `/api/schools/` `/api/classes/` `/api/teachers/` `/api/students/` | Management pages |
| CRUD | `/api/subjects/` `/api/lessons/` | Subjects & lessons (`GET /api/lessons/{id}/` includes materials) |
| POST | `/api/subjects/{id}/import-lessons/` | Bulk create/update lessons from CSV |
| POST | `/api/lessons/{id}/upload/` | Upload files for a lesson (field `files`, repeatable) |
| POST | `/api/subjects/{id}/upload/` | Upload subject-wide files (e.g. a full textbook) |
| GET/POST/DELETE | `/api/documents/` | List / upload (`subject`, `lesson?`, `files`) / delete materials |
| POST | `/api/documents/{id}/reprocess/` | Re-run extraction & chunking |
| GET | `/api/documents/{id}/chunks/` | Preview extracted text chunks |
| GET | `/api/qdrant-collections/` · POST `.../sync/` | Collection stats, refresh from live Qdrant |
| GET | `/api/knowledge/status/` | Qdrant health + document stats |
| CRUD | `/api/ai-models/` · POST `{id}/check/`, `check-all/`, `{id}/test/` | LLM status, ping, test prompt |
| CRUD | `/api/voice-models/` · POST `{id}/check/`, `check-all/` | Voice services |
| GET | `/api/dashboard/summary/` · `/api/reports/` | Dashboard cards, reports |
| POST | `/api/auth/token/` · `/api/auth/token/refresh/` | JWT login |

## Uploading lessons for each subject

1. **Create the subject** – `POST /api/subjects/` `{ "name": "Mathematics", "code": "MATH8", "grade": 8 }`.
   It gets a Qdrant collection automatically: `curriculum_mathematics`.
2. **Add lessons** – one at a time with `POST /api/lessons/`, or in bulk with a CSV:

   ```csv
   title,order,duration_minutes,status,description,objectives
   Linear Equations,1,35,Published,Solve equations in one variable,
   Quadratic Equations,2,40,Draft,,
   ```

   `POST /api/subjects/{id}/import-lessons/` (multipart field `file`). Re-importing updates lessons with the same title.
3. **Upload materials** – `POST /api/lessons/{id}/upload/` with one or more `files`.

What happens to each file:

| Type | Extensions | Result |
|---|---|---|
| Text | `.pdf` `.docx` `.txt` `.md` | Text extracted → split into ~1000-char chunks → status **Ready** |
| Slides / media | `.pptx` `.mp4` `.mov` `.webm` `.mp3` `.wav` `.m4a` | File stored → status **Stored** |
| Anything else | | Rejected (400) |

Files are saved under `media/materials/<SUBJECT_CODE>/lesson-<id>/`. Max size: `MAX_UPLOAD_MB` (default 50).

> **Next step – embeddings:** `knowledge/services.py → embed_and_upsert()` is the single place to plug in your
> embedding model (e.g. bge-m3) and push chunks to Qdrant. When it returns `True`, documents become **Indexed**.
> Video/audio can later be transcribed with Whisper and go through the same pipeline.

## Configuration (`.env`)

See `.env.example`. Key settings:

- `REQUIRE_AUTH=True` – require a JWT (`Authorization: Bearer <access>`) on every API call. Default `False` for local dev.
- `CORS_ALLOWED_ORIGINS` – the Next.js URL (default `http://localhost:3000`).
- `DB_ENGINE=postgres` + `DB_*` – switch from SQLite to Postgres (install `psycopg[binary]`).
- `QDRANT_URL`, `QDRANT_API_KEY` – Qdrant server.

AI model endpoints are stored per model (Django admin or `PATCH /api/ai-models/{id}/`). They must be
OpenAI-compatible (vLLM, Ollama `/v1`, llama.cpp server…): health check calls `GET {endpoint}/models`,
test prompt calls `POST {endpoint}/chat/completions`.

## Notes

- API fields are `snake_case` (e.g. `school_name`, `class_teacher`). Grades are numbers (`8`), not `"Grade 8"`.
- File processing runs inside the request — fine for a prototype. For big files move `process_document`
  to a background worker (Celery / RQ).


## First student teaching endpoint (Gemini)

The first classroom backend milestone adds `POST /api/teaching/ask/`.
It accepts `message`, `grade`, optional `language` (`en` or `ml`), optional
`subject` / `lesson`, and up to 10 prior conversation messages. It returns
`answer`, `model`, and `language`. The Gemini API key is read only by Django
from `GEMINI_API_KEY`; it must never be exposed in the Next.js browser bundle.

Example request:

```json
{
  "message": "Explain photosynthesis with a simple example.",
  "grade": 7,
  "language": "en",
  "subject": "Environmental Science",
  "lesson": "Photosynthesis"
}
```

Set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` in `backend/.env`.
This endpoint is an initial teaching-chat foundation, not yet textbook-grounded
RAG, persistent student personalization, voice streaming, or a Tavus session.

## Supernova virtual classroom (first integration slice)

The first classroom integration keeps **Django + Next.js**. Django owns student,
school, curriculum, lesson, knowledge, and learning-progress data. Tavus CVI owns
WebRTC/video, speech perception, turn-taking, interruption handling, and avatar
rendering. Gemini is the external LLM, called through the Tavus-compatible
OpenAI chat-completions endpoint in Django. Qdrant is the curriculum retrieval
store.

### New environment values

Set these in `backend/.env` (never expose them as `NEXT_PUBLIC_*` values):

```env
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
GEMINI_EMBEDDING_DIMENSION=768
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=
TAVUS_API_KEY=
TAVUS_PAL_ID=
TAVUS_LLM_SHARED_SECRET=
TAVUS_API_BASE=https://tavusapi.com/v2
```

### Knowledge-base ingestion

1. Create the Grade + Subject and lesson records in the admin application.
2. Upload approved SCERT/CBSE/NCERT or school-specific PDFs in Knowledge Base.
3. Leave **School scope** empty for shared curriculum; choose a school for private
   school materials.
4. Django extracts text, chunks it, embeds it with Gemini, and upserts vectors to
   Qdrant. Documents show `Indexed` only after successful upsert. If Qdrant or
   Gemini embedding is unavailable, extracted chunks remain `Ready` for retry.
5. Retrieval is filtered by subject, grade, lesson and (when applicable) school.
   A school's query can see shared documents plus documents belonging to that
   school, never another school's private documents.

### Tavus PAL configuration (manual)

Create/use a **Full Pipeline** PAL with the chosen face/voice and configure its
custom OpenAI-compatible LLM endpoint as:

`https://YOUR_PUBLIC_DJANGO_HOST/api/tavus/v1/chat/completions`

Set its bearer/API-key value to the same `TAVUS_LLM_SHARED_SECRET`. The endpoint
expects Tavus to forward the conversation's `conversational_context` as a system
message; that context contains `SUPERNOVA_SESSION_ID`. This binds each live
conversation to the right student, school, grade, subject and lesson so the
Django endpoint can retrieve the correct Qdrant material on every turn.

### New classroom API

- `POST /api/teaching/sessions/` — body: `student_id`, `subject_id`, `lesson_id`,
  `language` (`en` or `ml`). Creates a persistent session and a Tavus conversation.
- `POST /api/teaching/sessions/{public_id}/finish/` — submits the transcript,
  covered concepts and summary, ends Tavus, and generates a five-question
  curriculum-grounded assessment.
- `POST /api/teaching/sessions/{public_id}/assessment/submit/` — body:
  `{"answers":[{"question_id":"q1","selected_option":0}]}`. Scores the quiz
  and updates the student's persistent learning profile.
- `POST /api/tavus/v1/chat/completions` — protected custom LLM endpoint for Tavus.

### Important first-version boundaries

- The Tavus PAL must be configured manually and the Django endpoint must be
  reachable over public HTTPS; localhost is not reachable by Tavus.
- The student-facing Next.js classroom screen and automatic Tavus transcript
  webhook ingestion are the next UI/integration tasks. The finish endpoint
  currently accepts a transcript from the client.
- Configure real student authentication and enforce tenant permissions before
  production. The current development setting `REQUIRE_AUTH=False` is not a
  production security posture.
- Existing legacy model-admin/document-analysis screens may still contain old
  local-model references; the new classroom/RAG path does not call those models.

### Curriculum board selection

Each school now has a curriculum board (`SCERT`, `CBSE`, `NCERT`, or `OTHER`).
Each uploaded document is tagged with its board and may be global or restricted
to one school. Retrieval requires the selected student's board and only returns
shared materials for that board plus materials scoped to that student's school.
This prevents a CBSE student from receiving Kerala SCERT chunks simply because
the grade and subject names match.

### Frontend dependency

The Next.js live classroom uses Daily's client (Tavus's WebRTC room transport).
After pulling this branch, run `npm install` in the Next.js project to install
`@daily-co/daily-js` and refresh the lockfile if your package manager requests it.
