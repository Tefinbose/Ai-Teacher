# AI Teacher implementation progress

## Milestone 1 — Gemini teaching API foundation

Implemented:
- Added a server-side Gemini provider in `backend/ai_services/teaching.py`.
- Added `POST /api/teaching/ask/` with validation for learner grade, English/Malayalam response language, optional subject/lesson context, and bounded conversation history.
- Added `GEMINI_API_KEY` and `GEMINI_MODEL` configuration. The key is read by Django only and must not be exposed to the browser.
- Added the `google-genai` backend dependency, `.env.example`, API documentation, and API tests.

Request example:

```json
{
  "message": "Explain photosynthesis with a simple example.",
  "grade": 7,
  "language": "en",
  "subject": "Environmental Science",
  "lesson": "Photosynthesis"
}
```

Endpoint: `POST http://127.0.0.1:8000/api/teaching/ask/`

## Not implemented yet

This endpoint is a general teaching-chat foundation only. It does not yet retrieve textbook chunks, use Qdrant, persist student profiles, track mastery, stream live audio, manage classroom states, or connect Tavus. Those will be implemented as separate milestones and tested before integration.

## Validation performed in this environment

- Python syntax compilation (`python -m compileall -q backend`) passed.
- Full Django tests were not run because the extracted workspace does not have the backend virtual environment or Django dependencies installed.
- The Next.js frontend was not changed in this milestone because `node_modules` is absent and the repository's `AGENTS.md` requires consulting the installed Next.js version's local documentation before editing frontend code.
