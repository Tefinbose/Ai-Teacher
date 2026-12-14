"""Extract and import Subjects & Lessons directly from uploaded PDF files."""

import io
import json
import logging
import re
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import DataError, IntegrityError, transaction
from pypdf import PdfReader

from knowledge.services import create_documents

from .models import Lesson, Subject

logger = logging.getLogger(__name__)

HEADING_RE = re.compile(
    r"^(?:(?:lesson|chapter|unit|module|topic|section)\s*(\d+)[\s:.\-–—]+|(\d{1,2})[.)]\s+)(.{3,140})$",
    re.IGNORECASE,
)
GRADE_RE = re.compile(r"\b(?:grade|class|std|standard)\s*(\d{1,2})\b", re.IGNORECASE)


def extract_pdf_text_from_bytes(pdf_bytes: bytes) -> tuple[str, list[str]]:
    """Return (full_text, per_page_texts) from raw PDF bytes, or raise ValueError."""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise ValueError(f"Invalid or corrupted PDF file: {exc}") from exc

    if not reader.pages:
        raise ValueError("The uploaded PDF has 0 pages.")

    pages: list[str] = []
    for page in reader.pages:
        txt = (page.extract_text() or "").strip()
        if txt:
            pages.append(txt)

    full_text = "\n\n".join(pages).strip()
    if not full_text:
        raise ValueError("No readable text found in this PDF (scanned image PDFs require OCR).")
    return full_text, pages


def make_subject_code(name: str, grade: int) -> str:
    """Build a short uppercase subject code <= 20 chars, e.g. 'Environmental Science', 8 -> 'ENVSCI8'."""
    words = [re.sub(r"[^A-Za-z0-9]", "", w).upper() for w in name.split()]
    words = [w for w in words if w]
    if not words:
        base = "SUBJ"
    elif len(words) == 1:
        base = words[0][:10]
    else:
        base = "".join(w[:3] for w in words[:4])[:14]
    return f"{base}{grade}"[:20]


def _detect_grade(text: str, fallback: int = 8) -> int:
    match = GRADE_RE.search(text[:2000])
    if match:
        g = int(match.group(1))
        if 1 <= g <= 12:
            return g
    return fallback


def _deterministic_extract(full_text: str, pages: list[str], filename_stem: str) -> dict[str, Any]:
    """Fast, zero-hallucination fallback parser that detects subject & lessons from PDF headings."""
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in full_text.splitlines() if ln.strip()]

    # Detect subject name from first meaningful title line or filename
    subject_name = ""
    for ln in lines[:8]:
        cleaned = re.sub(r"\b(?:syllabus|curriculum|notes|textbook|grade\s*\d+|class\s*\d+)\b", "", ln, flags=re.I)
        cleaned = cleaned.strip(" :-–—|•#*")
        if 3 <= len(cleaned) <= 80 and not HEADING_RE.match(ln):
            subject_name = cleaned
            break
    if not subject_name:
        subject_name = filename_stem.replace("_", " ").replace("-", " ").strip().title() or "General Studies"

    grade = _detect_grade(full_text, fallback=8)

    lessons: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    body_lines: list[str] = []

    def flush_current():
        nonlocal current, body_lines
        if current:
            desc = " ".join(body_lines).strip()[:500]
            current["description"] = desc
            lessons.append(current)
        current = None
        body_lines = []

    for ln in lines:
        m = HEADING_RE.match(ln)
        if m:
            title = m.group(3).strip(" :-–—.")
            if 3 <= len(title) <= 180:
                flush_current()
                num_str = m.group(1) or m.group(2)
                order = int(num_str) if num_str and num_str.isdigit() else len(lessons) + 1
                current = {
                    "title": title[:200],
                    "order": max(1, order),
                    "duration_minutes": 35,
                    "description": "",
                    "objectives": "",
                }
                continue
        if current is not None and len(body_lines) < 5:
            body_lines.append(ln)

    flush_current()

    # If no explicit Lesson/Chapter/Unit/numbered headings exist, create one lesson per page (up to 10) or one main lesson
    if not lessons:
        if 2 <= len(pages) <= 8:
            for idx, pg in enumerate(pages, start=1):
                pg_lines = [ln.strip() for ln in pg.splitlines() if ln.strip()]
                first_ln = pg_lines[0][:120] if pg_lines else f"{subject_name} — Part {idx}"
                title = first_ln if len(first_ln) >= 4 else f"{subject_name} — Part {idx}"
                desc = " ".join(pg_lines[1:4]).strip()[:400]
                lessons.append(
                    {
                        "title": title[:200],
                        "order": idx,
                        "duration_minutes": 30,
                        "description": desc,
                        "objectives": "",
                    }
                )
        else:
            clean_title = filename_stem.replace("_", " ").replace("-", " ").strip() or subject_name
            lessons.append(
                {
                    "title": clean_title[:200],
                    "order": 1,
                    "duration_minutes": 35,
                    "description": " ".join(lines[1:5]).strip()[:400],
                    "objectives": "",
                }
            )

    # Deduplicate lesson titles preserving order
    seen_titles: set[str] = set()
    unique_lessons: list[dict[str, Any]] = []
    for idx, item in enumerate(lessons, start=1):
        key = item["title"].lower()
        if key not in seen_titles:
            seen_titles.add(key)
            item["order"] = item.get("order") or idx
            unique_lessons.append(item)

    return {
        "subject_name": subject_name[:120],
        "grade": grade,
        "subject_description": " ".join(lines[:3]).strip()[:400],
        "lessons": unique_lessons[:30],
    }


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    cleaned = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace:
            cleaned = brace.group(0)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except ValueError:
        return None


def _gemini_extract(full_text: str, fallback: dict[str, Any], use_ai: bool = True) -> dict[str, Any]:
    """Use Gemini (if configured and use_ai=True) to refine subject & lessons strictly from PDF text."""
    if not use_ai or not getattr(settings, "GEMINI_API_KEY", ""):
        return fallback

    excerpt = full_text[:8000]
    prompt = (
        "You extract curriculum subjects and lessons strictly from an uploaded syllabus/lesson PDF.\n"
        "Use ONLY facts present in <PDF_TEXT>. Do NOT invent unrelated lessons.\n"
        "Return ONLY valid JSON with this exact structure:\n"
        "{\n"
        '  "subject_name": "string",\n'
        '  "grade": 8,\n'
        '  "subject_description": "short summary from PDF",\n'
        '  "lessons": [\n'
        '    {"title": "Lesson title", "order": 1, "duration_minutes": 35, "description": "short description", "objectives": "key objectives"}\n'
        "  ]\n"
        "}\n\n"
        f"<PDF_TEXT>\n{excerpt}\n</PDF_TEXT>"
    )
    try:
        from google import genai
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config={"response_mime_type": "application/json", "temperature": 0.0},
        )
        raw_text = getattr(response, "text", "") or ""
    except Exception:
        logger.warning("Gemini PDF structure extraction failed; falling back to deterministic parser.", exc_info=True)
        return fallback

    parsed = _parse_json_object(raw_text)
    if not parsed or not isinstance(parsed.get("lessons"), list) or not parsed["lessons"]:
        return fallback

    clean_lessons: list[dict[str, Any]] = []
    seen: set[str] = set()
    for idx, raw in enumerate(parsed["lessons"][:30], start=1):
        if not isinstance(raw, dict):
            continue
        title = str(raw.get("title") or "").strip()[:200]
        if not title or title.lower() in seen:
            continue
        seen.add(title.lower())
        try:
            order = max(1, int(raw.get("order") or idx))
        except (TypeError, ValueError):
            order = idx
        try:
            duration = max(5, min(300, int(raw.get("duration_minutes") or 35)))
        except (TypeError, ValueError):
            duration = 35
        clean_lessons.append(
            {
                "title": title,
                "order": order,
                "duration_minutes": duration,
                "description": str(raw.get("description") or "").strip()[:1000],
                "objectives": str(raw.get("objectives") or "").strip()[:1000],
            }
        )

    if not clean_lessons:
        return fallback

    try:
        grade = int(parsed.get("grade") or fallback["grade"])
        if not 1 <= grade <= 12:
            grade = fallback["grade"]
    except (TypeError, ValueError):
        grade = fallback["grade"]

    return {
        "subject_name": str(parsed.get("subject_name") or fallback["subject_name"]).strip()[:120]
        or fallback["subject_name"],
        "grade": grade,
        "subject_description": str(parsed.get("subject_description") or fallback["subject_description"]).strip()[:500],
        "lessons": clean_lessons,
    }


def _resolve_or_upsert_subject(
    code_override: str,
    name: str,
    grade: int,
    description: str,
) -> tuple[Subject, bool]:
    """Create or update a Subject safely without violating unique_subject_per_grade or unique code."""
    clean_name = name.strip()[:120] or "General Studies"
    code = code_override.strip().upper()[:20] if code_override.strip() else ""

    # Check if (name, grade) already exists first so we reuse its code cleanly
    by_name_grade = Subject.objects.filter(name__iexact=clean_name, grade=grade).first()
    if by_name_grade and not code:
        if description and not by_name_grade.description:
            by_name_grade.description = description
            by_name_grade.save(update_fields=["description", "updated_at"])
        return by_name_grade, False

    if not code:
        code = make_subject_code(clean_name, grade)

    if by_name_grade and by_name_grade.code.upper() != code:
        # Reuse existing subject for this (name, grade) rather than failing on unique_subject_per_grade
        if description:
            by_name_grade.description = description
            by_name_grade.save(update_fields=["description", "updated_at"])
        return by_name_grade, False

    defaults: dict[str, Any] = {"name": clean_name, "grade": grade}
    if description:
        defaults["description"] = description

    with transaction.atomic():
        subject, created = Subject.objects.update_or_create(code=code, defaults=defaults)
    return subject, created


def import_curriculum_from_pdf(
    upload,
    *,
    subject_name: str = "",
    subject_code: str = "",
    grade: int | None = None,
    lesson_status: str = Lesson.LessonStatus.PUBLISHED,
    use_ai: bool = False,
    user=None,
) -> dict[str, Any]:
    """Parse an uploaded PDF, create/update the Subject & its Lessons, and store the PDF document."""
    pdf_bytes = upload.read()
    stem = Path(upload.name).stem
    full_text, pages = extract_pdf_text_from_bytes(pdf_bytes)

    baseline = _deterministic_extract(full_text, pages, stem)
    extracted = _gemini_extract(full_text, baseline, use_ai=use_ai)

    final_name = subject_name.strip()[:120] or extracted["subject_name"]
    final_grade = grade if (grade is not None and 1 <= grade <= 12) else extracted["grade"]
    final_desc = extracted["subject_description"]

    valid_statuses = {s.value.lower(): s.value for s in Lesson.LessonStatus}
    final_status = valid_statuses.get((lesson_status or "published").lower(), Lesson.LessonStatus.PUBLISHED)

    stats = {
        "subjects_created": 0,
        "subjects_updated": 0,
        "lessons_created": 0,
        "lessons_updated": 0,
        "documents_stored": 0,
    }
    errors: list[dict[str, Any]] = []

    try:
        subject, sub_created = _resolve_or_upsert_subject(subject_code, final_name, final_grade, final_desc)
    except (IntegrityError, DataError) as exc:
        raise ValueError(f"Could not save subject '{final_name}': {exc}") from exc

    stats["subjects_created" if sub_created else "subjects_updated"] += 1

    saved_lessons: list[Lesson] = []
    for idx, item in enumerate(extracted["lessons"], start=1):
        try:
            with transaction.atomic():
                lesson, les_created = Lesson.objects.update_or_create(
                    subject=subject,
                    title=item["title"][:200],
                    defaults={
                        "order": item["order"],
                        "duration_minutes": item["duration_minutes"],
                        "status": final_status,
                        "description": item.get("description", ""),
                        "objectives": item.get("objectives", ""),
                    },
                )
            saved_lessons.append(lesson)
            stats["lessons_created" if les_created else "lessons_updated"] += 1
        except (IntegrityError, DataError) as exc:
            errors.append({"line": idx, "error": f"Could not save lesson '{item['title']}': {exc}"})

    # Rewind upload stream and also store & chunk the PDF as a Knowledge Base document for this subject
    upload.seek(0)
    target_lesson = saved_lessons[0] if len(saved_lessons) == 1 else None
    docs = create_documents([upload], subject=subject, lesson=target_lesson, user=user)
    stats["documents_stored"] = len(docs)

    return {
        **stats,
        "subject": {"id": subject.id, "code": subject.code, "name": subject.name, "grade": subject.grade},
        "lessons": [l.title for l in saved_lessons],
        "errors": errors,
    }


def import_subject_lessons_from_pdf(
    subject: Subject,
    upload,
    *,
    lesson_status: str = Lesson.LessonStatus.PUBLISHED,
    use_ai: bool = False,
    user=None,
) -> dict[str, Any]:
    """Extract lessons from an uploaded PDF into an existing Subject, and store the PDF document."""
    pdf_bytes = upload.read()
    stem = Path(upload.name).stem
    full_text, pages = extract_pdf_text_from_bytes(pdf_bytes)

    baseline = _deterministic_extract(full_text, pages, stem)
    extracted = _gemini_extract(full_text, baseline, use_ai=use_ai)

    valid_statuses = {s.value.lower(): s.value for s in Lesson.LessonStatus}
    final_status = valid_statuses.get((lesson_status or "published").lower(), Lesson.LessonStatus.PUBLISHED)

    created, updated = 0, 0
    errors: list[dict[str, Any]] = []
    next_order = (subject.lessons.order_by("-order").values_list("order", flat=True).first() or 0) + 1
    saved_lessons: list[Lesson] = []

    for idx, item in enumerate(extracted["lessons"], start=1):
        try:
            with transaction.atomic():
                lesson, was_created = Lesson.objects.update_or_create(
                    subject=subject,
                    title=item["title"][:200],
                    defaults={
                        "order": next_order if was_order_default(extracted["lessons"]) else item["order"],
                        "duration_minutes": item["duration_minutes"],
                        "status": final_status,
                        "description": item.get("description", ""),
                        "objectives": item.get("objectives", ""),
                    },
                )
            saved_lessons.append(lesson)
            created += int(was_created)
            updated += int(not was_created)
            next_order += 1
        except (IntegrityError, DataError) as exc:
            errors.append({"line": idx, "error": f"Could not save lesson '{item['title']}': {exc}"})

    upload.seek(0)
    target_lesson = saved_lessons[0] if len(saved_lessons) == 1 else None
    docs = create_documents([upload], subject=subject, lesson=target_lesson, user=user)

    return {
        "created": created,
        "updated": updated,
        "documents_stored": len(docs),
        "lessons": [l.title for l in saved_lessons],
        "errors": errors,
    }


def was_order_default(items: list[dict[str, Any]]) -> bool:
    return len(items) == 1 and items[0].get("order") == 1

