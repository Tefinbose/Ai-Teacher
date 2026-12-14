import json
import logging
from django.conf import settings
from django.utils import timezone

from common.http import http_json
from knowledge.services import retrieve_curriculum_context
from .models import ClassAssessment, StudentLearningProfile, TeachingSession

logger = logging.getLogger(__name__)


class TavusConfigurationError(Exception):
    pass


def _build_custom_greeting(session: TeachingSession, teacher_name: str, recent_sessions, profile: StudentLearningProfile) -> str:
    first_name = (session.student.name or "there").split()[0]
    lesson_title = session.lesson.title
    subject_name = session.subject.name
    last_session = recent_sessions[0] if recent_sessions else None
    review_hint = profile.needs_review[-1] if profile.needs_review else ""

    if session.language == "ml":
        continuity = ""
        if last_session:
            continuity = f" കഴിഞ്ഞ ക്ലാസ്സിൽ നമ്മൾ {last_session.lesson.title} പഠിച്ചിരുന്നു."
        elif review_hint:
            continuity = f" നമുക്ക് {review_hint} കൂടി ഒന്ന് ഓർത്തെടുക്കാം."
        return (
            f"നമസ്കാരം {first_name}! ഞാൻ നിങ്ങളുടെ ടീച്ചർ {teacher_name} ആണ്.{continuity} "
            f"ഇന്ന് നമ്മൾ ക്ലാസ് {session.subject.grade} {subject_name}-ലെ '{lesson_title}' എന്ന പാഠം പഠിക്കാൻ തുടങ്ങാം. "
            f"നമുക്ക് ആദ്യ ആശയം തുടങ്ങാം — നിങ്ങൾക്ക് എന്തെങ്കിലും സംശയം ഉണ്ടെങ്കിൽ എപ്പോൾ വേണമെങ്കിലും ചോദിക്കാം!"
        )

    continuity = ""
    if last_session:
        continuity = f" Great to see you again after our last class on {last_session.lesson.title}."
    elif review_hint:
        continuity = f" We'll also quickly reinforce {review_hint} as we go."
    return (
        f"Hello {first_name}! I'm {teacher_name}, your AI teacher.{continuity} "
        f"Today we're starting Class {session.subject.grade} {subject_name}: {lesson_title}. "
        f"Let's dive right into the first key idea, and feel free to interrupt anytime with questions!"
    )


def create_tavus_conversation(session: TeachingSession) -> dict:
    if not settings.TAVUS_API_KEY or not settings.TAVUS_PAL_ID:
        raise TavusConfigurationError("Configure TAVUS_API_KEY and TAVUS_PAL_ID in backend/.env.")
    language_name = "Malayalam" if session.language == "ml" else "English"
    teacher_name = getattr(settings, "DEFAULT_TEACHER_NAME", "Maya") or "Maya"
    lesson = session.lesson
    profile, _ = StudentLearningProfile.objects.get_or_create(student=session.student)
    recent_sessions = list(
        session.student.teaching_sessions.exclude(pk=session.pk)
        .filter(status=TeachingSession.Status.COMPLETED)
        .select_related("subject", "lesson")
        .order_by("-ended_at")[:5]
    )
    previous_class_notes = [
        f"{item.subject.name} / {item.lesson.title}: {item.summary or 'Completed class'}"
        for item in recent_sessions
    ]
    learning_context = (
        f"Student learning history: strengths={profile.strengths}; needs_review={profile.needs_review}; "
        f"mastered_concepts={profile.mastered_concepts}; learning_notes={profile.learning_notes}. "
        f"Previous class summaries (newest first): {previous_class_notes}."
    )
    context = f"""You are {teacher_name}, a warm, patient, highly capable SCERT school teacher for Grade {session.subject.grade}.
Teach the {session.subject.name} lesson '{lesson.title}' to the student. Use {language_name} throughout.
Follow the approved SCERT curriculum for this grade and lesson. Teach in small steps, use age-appropriate examples,
ask short understanding-check questions, respond to student interruptions and doubts, then resume the lesson
without repeating completed material. Never pretend to have covered a concept that was not taught.
Lesson description: {lesson.description}
Learning objectives: {lesson.objectives}
{learning_context}
For every response, keep spoken delivery natural and concise. If a student asks something outside the lesson,
answer briefly if appropriate, then gently return to the lesson.
SUPERNOVA_SESSION_ID: {session.public_id}
"""
    custom_greeting = _build_custom_greeting(session, teacher_name, recent_sessions, profile)
    payload = {
        "persona_id": settings.TAVUS_PAL_ID,
        "conversation_name": f"Class {session.subject.grade} {session.subject.name}: {lesson.title}"[:100],
        "conversational_context": context,
        "custom_greeting": custom_greeting,
        "properties": {"max_call_duration": 900, "participant_left_timeout": 45},
    }
    result = http_json(
        f"{settings.TAVUS_API_BASE.rstrip('/')}/conversations", method="POST", payload=payload,
        headers={"x-api-key": settings.TAVUS_API_KEY}, timeout=30,
    )
    if not result.ok:
        raise RuntimeError(f"Tavus conversation creation failed: {result.error}")
    data = result.data or {}
    conversation_id = data.get("conversation_id")
    conversation_url = data.get("conversation_url")
    if not conversation_id or not conversation_url:
        raise RuntimeError("Tavus response did not include conversation_id and conversation_url.")
    session.mark_active(conversation_id, conversation_url)
    return data


def end_tavus_conversation(session: TeachingSession) -> None:
    if not session.tavus_conversation_id or not settings.TAVUS_API_KEY:
        return
    result = http_json(
        f"{settings.TAVUS_API_BASE.rstrip('/')}/conversations/{session.tavus_conversation_id}/end",
        method="POST", payload={}, headers={"x-api-key": settings.TAVUS_API_KEY}, timeout=15,
    )
    if not result.ok and result.status_code not in (404, 409):
        raise RuntimeError(f"Tavus conversation end failed: {result.error}")


def summarize_teaching_session(session: TeachingSession, transcript: list[dict]) -> dict:
    """Extract durable learning progress from the live class transcript."""
    if not settings.GEMINI_API_KEY or not transcript:
        return {"summary": "", "covered_concepts": [], "strengths": [], "needs_review": []}
    from google import genai
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    language = "Malayalam" if session.language == "ml" else "English"
    compact = "\n".join(
        f"{str(turn.get('role', 'student')).upper()}: {str(turn.get('content', turn.get('text', '')))[:1200]}"
        for turn in transcript[-80:]
    )
    prompt = f"""Review this completed Grade {session.subject.grade} {session.subject.name} class on {session.lesson.title}.
Write the summary in {language}. Distinguish concepts actually explained from concepts merely mentioned.
Return ONLY JSON with keys: summary (2-4 sentences), covered_concepts (array of short strings),
strengths (array of short strings evidenced by the student's responses), needs_review (array of short strings
where the student showed confusion or could not answer). Do not infer ability from silence.
TRANSCRIPT:\n{compact}"""
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL, contents=prompt,
        config={"response_mime_type": "application/json", "temperature": 0.1},
    )
    data = json.loads((response.text or "{}").strip())
    return {
        "summary": str(data.get("summary", ""))[:5000],
        "covered_concepts": [str(x)[:200] for x in data.get("covered_concepts", [])][:30],
        "strengths": [str(x)[:200] for x in data.get("strengths", [])][:30],
        "needs_review": [str(x)[:200] for x in data.get("needs_review", [])][:30],
    }


def build_assessment(session: TeachingSession) -> ClassAssessment:
    """Create a short lesson-end quiz from retrieved SCERT curriculum excerpts."""
    curriculum = session.student.school.curriculum if session.student.school_id else "SCERT"
    excerpts = retrieve_curriculum_context(
        subject=session.subject,
        lesson=session.lesson,
        question=f"{session.lesson.title} learning objectives key concepts",
        school_id=None,
        curriculum=curriculum,
        limit=10,
    )
    if not excerpts:
        raise RuntimeError("No indexed lesson content is available to generate a curriculum-grounded assessment.")
    from google import genai
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    context = "\n\n".join(item.get("text", "") for item in excerpts)
    language = "Malayalam" if session.language == "ml" else "English"
    prompt = f"""Create a 5-question end-of-class assessment for a Grade {session.subject.grade} student.
Subject: {session.subject.name}. Lesson: {session.lesson.title}. Language: {language}.
Use only the curriculum excerpts below. Make questions age-appropriate and test understanding, not memorization only.
Return ONLY JSON: {{"questions":[{{"id":"q1","type":"mcq","question":"...","options":["A...","B...","C...","D..."],"correct_option":0,"explanation":"...","concept":"..."}}]}}.
Exactly 5 questions. correct_option must be 0-3.\n\nCURRICULUM:\n{context}"""
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL, contents=prompt,
        config={"response_mime_type": "application/json", "temperature": 0.2},
    )
    data = json.loads((response.text or "{}").strip())
    questions = data.get("questions", [])
    if len(questions) != 5:
        raise RuntimeError("Assessment generator did not return exactly five questions.")
    assessment, _ = ClassAssessment.objects.update_or_create(
        session=session, defaults={"questions": questions, "max_score": len(questions)}
    )
    return assessment


def score_assessment(assessment: ClassAssessment, answers: list[dict]) -> ClassAssessment:
    answer_map = {str(item.get("question_id")): item.get("selected_option") for item in answers}
    score = 0
    concept_results = {}
    for question in assessment.questions:
        selected = answer_map.get(str(question.get("id")))
        correct = selected == question.get("correct_option")
        score += int(correct)
        concept = question.get("concept", "General understanding")
        concept_results.setdefault(concept, []).append(correct)
    needs_review = [name for name, outcomes in concept_results.items() if not all(outcomes)]
    mastered = [name for name, outcomes in concept_results.items() if all(outcomes)]
    assessment.answers = answers
    assessment.score = score
    assessment.feedback = f"You scored {score} out of {assessment.max_score}. Review: {', '.join(needs_review) if needs_review else 'No major gaps identified.'}"
    assessment.completed_at = timezone.now()
    assessment.save()
    profile, _ = StudentLearningProfile.objects.get_or_create(student=assessment.session.student)
    profile.needs_review = list(dict.fromkeys(profile.needs_review + needs_review))[-50:]
    profile.mastered_concepts = list(dict.fromkeys(profile.mastered_concepts + mastered))[-100:]
    profile.save(update_fields=["needs_review", "mastered_concepts", "updated_at"])
    return assessment
