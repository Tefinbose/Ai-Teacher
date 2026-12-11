"""Syllabus-grounded Gemini teaching responses."""

import logging
import os

from django.conf import settings

logger = logging.getLogger(__name__)
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


def generate_teaching_response(
    *, message: str, grade: int, language: str = "en", subject: str = "", lesson: str = "",
    subject_id: int | None = None, lesson_id: int | None = None, student_id: int | None = None, school_id: int | None = None,
    history: list[dict[str, str]] | None = None,
) -> dict:
    """Generate an age-appropriate answer grounded in the selected curriculum when available."""
    api_key = getattr(settings, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return {"ok": False, "status": "not_configured", "error": "Gemini is not configured on the server."}

    model = getattr(settings, "GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    language_name = "Malayalam" if language == "ml" else "English"
    subject_obj = lesson_obj = None
    retrieved: list[dict] = []
    if subject_id or lesson_id:
        from curriculum.models import Lesson, Subject
        from schools.models import School
        from knowledge.services import retrieve_curriculum_context

        if subject_id:
            subject_obj = Subject.objects.filter(pk=subject_id, grade=grade).first()
        elif lesson_id:
            lesson_obj = Lesson.objects.select_related("subject").filter(pk=lesson_id).first()
            subject_obj = lesson_obj.subject if lesson_obj else None
        if not subject_obj:
            return {"ok": False, "status": "invalid_curriculum", "error": "The selected subject does not match this grade."}
        if lesson_id:
            lesson_obj = Lesson.objects.filter(pk=lesson_id, subject=subject_obj).first()
            if not lesson_obj:
                return {"ok": False, "status": "invalid_curriculum", "error": "The selected lesson does not belong to this subject."}
        subject = subject_obj.name
        if lesson_obj:
            lesson = lesson_obj.title
        try:
            school = School.objects.filter(pk=school_id).first() if school_id else None
            retrieved = retrieve_curriculum_context(
                subject=subject_obj, lesson=lesson_obj, question=message,
                school_id=school_id, curriculum=school.curriculum if school else None, limit=6,
            )
        except Exception:
            logger.exception("Curriculum retrieval failed")
            return {"ok": False, "status": "retrieval_unavailable", "error": "The curriculum search service is temporarily unavailable."}

    if (subject_id or lesson_id) and not retrieved:
        return {
            "ok": False, "status": "no_curriculum_material",
            "error": "No indexed textbook material was found for this grade, subject and lesson. Ask an administrator to upload and index the approved curriculum material.",
        }

    system_instruction = (
        "You are a patient, excellent school teacher for learners in grades 1 through 12. "
        f"The learner is in grade {grade}. Respond in {language_name}. "
        "Teach interactively: explain one idea at a time, use age-appropriate examples, check understanding, "
        "and adapt complexity to the learner's answer. Stay aligned with the selected syllabus and lesson. "
        "Use the supplied curriculum excerpts as the primary source of truth. Do not invent textbook facts, "
        "page numbers, or citations. If the excerpts do not contain the answer, say that the uploaded material "
        "does not cover it and clearly label any general explanation as additional context. Keep spoken answers concise."
    )
    context_lines = [f"Grade: {grade}"]
    if subject:
        context_lines.append(f"Subject: {subject}")
    if lesson:
        context_lines.append(f"Current lesson: {lesson}")
    if retrieved:
        context_lines.append("Approved curriculum excerpts (retrieved from the school's knowledge base):")
        for index, item in enumerate(retrieved, start=1):
            context_lines.append(
                f"[Source {index}: {item.get('document_title', 'Curriculum material')}; "
                f"lesson={item.get('lesson_title') or 'general'}; relevance={item.get('score', 0):.3f}]\n"
                f"{item.get('text', '')}"
            )
    transcript = []
    for item in (history or [])[-10:]:
        role = "Student" if item["role"] == "user" else "Teacher"
        transcript.append(f"{role}: {item['content']}")
    transcript.append(f"Student: {message}")
    prompt = "\n\n".join(context_lines + ["Recent conversation:"] + transcript)

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model, contents=prompt,
            config={"system_instruction": system_instruction, "temperature": 0.35},
        )
        answer = (getattr(response, "text", None) or "").strip()
        if not answer:
            return {"ok": False, "status": "empty_response", "error": "The AI returned an empty response."}
        sources = [
            {"document_id": item.get("document_id"), "title": item.get("document_title"),
             "lesson": item.get("lesson_title"), "chunk_id": item.get("chunk_id"), "score": item.get("score")}
            for item in retrieved
        ]
        return {"ok": True, "answer": answer, "model": model, "language": language, "grounded": bool(retrieved), "sources": sources}
    except Exception:
        logger.exception("Gemini teaching request failed")
        return {"ok": False, "status": "provider_error", "error": "The teaching service could not complete the request."}
