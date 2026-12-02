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

