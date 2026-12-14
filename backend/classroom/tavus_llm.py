"""OpenAI-compatible custom LLM endpoint for Tavus CVI.

Configure this HTTPS URL as the custom LLM endpoint in the Tavus PAL. The PAL's
conversational_context includes SUPERNOVA_SESSION_ID, which binds each request
to the student's grade, subject, and lesson in Django.
"""
import json
import logging
import secrets
import time
import uuid

from django.conf import settings
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt

from classroom.models import TeachingSession
from knowledge.services import retrieve_curriculum_context

logger = logging.getLogger(__name__)


def _content(value):
    if isinstance(value, list):
        return " ".join(str(item.get("text", "")) if isinstance(item, dict) else str(item) for item in value)
    return str(value or "")


def _messages_to_text(messages):
    return "\n\n".join(f"{item.get('role', 'user').upper()}: {_content(item.get('content'))}" for item in messages)


def _session_id(messages):
    for item in messages:
        content = _content(item.get("content"))
        for marker in ("SUPERNOVA_SESSION_ID:", "SESSION_ID:"):
            if marker in content:
                return content.split(marker, 1)[1].strip().split()[0]
    return None


def _latest_user_message(messages):
    for item in reversed(messages):
        if item.get("role") == "user":
            return _content(item.get("content")).strip()
    return ""


def _gemini_stream(prompt, model):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return client.models.generate_content_stream(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.35),
    )


@csrf_exempt
def tavus_chat_completions(request):
    if request.method != "POST":
        return HttpResponse(status=405)
    secret = settings.TAVUS_LLM_SHARED_SECRET
    if not secret:
        return JsonResponse({"error": "Tavus LLM endpoint is not configured."}, status=503)
    expected = f"Bearer {secret}"
    supplied = request.headers.get("Authorization", "")
    if not secrets.compare_digest(supplied, expected):
        return JsonResponse({"error": "Unauthorized"}, status=401)
    if not settings.GEMINI_API_KEY:
        return JsonResponse({"error": "Gemini is not configured."}, status=503)
    try:
        body = json.loads(request.body or b"{}")
        messages = body.get("messages") or []
        session_id = _session_id(messages)
        if not session_id:
            return JsonResponse({"error": "Missing Supernova session context."}, status=400)
        session = TeachingSession.objects.select_related("student", "student__school", "subject", "lesson").get(public_id=session_id)
        question = _latest_user_message(messages)
        if not question:
            return JsonResponse({"error": "No student message was supplied."}, status=400)

        curriculum = session.student.school.curriculum if session.student.school_id else "SCERT"
        try:
            retrieved = retrieve_curriculum_context(
                subject=session.subject,
                lesson=session.lesson,
                question=question,
                school_id=None,
                curriculum=curriculum,
                limit=6,
            )
        except Exception as exc:
            logger.warning("Qdrant retrieval unavailable for session %s: %s", session.public_id, exc)
            retrieved = []

        if not retrieved:
            context = "No matching indexed excerpt was retrieved. Do not invent textbook-specific facts. Teach from the lesson description/objectives and explain clearly when a detail is not in the uploaded textbook."
        else:
            context = "\n\n".join(
                f"[Curriculum source: {item.get('document_title')} | chunk {item.get('chunk_id')}]\n{item.get('text', '')}"
                for item in retrieved
            )
        lang = "Malayalam" if session.language == "ml" else "English"
        teacher_name = getattr(settings, "DEFAULT_TEACHER_NAME", "Maya") or "Maya"
        system = (
            f"You are {teacher_name}, an excellent, patient SCERT Grade {session.subject.grade} {session.subject.name} teacher. "
            f"Speak in {lang}. Teach the lesson '{session.lesson.title}' according to the supplied approved SCERT curriculum. "
            "Use age-appropriate spoken language, examples, and short explanations. Answer interruptions first, "
            "then help the student resume the lesson. Ask occasional comprehension questions. Never invent page numbers "
            "or claim unsupported material is in the textbook. If retrieval returns no relevant material, be transparent."
        )
        prompt = f"SYSTEM INSTRUCTIONS:\n{system}\n\nRETRIEVED CURRICULUM CONTEXT:\n{context}\n\nCONVERSATION:\n{_messages_to_text(messages)}\n\nASSISTANT:"
        model = body.get("model") or settings.GEMINI_MODEL
        stream = bool(body.get("stream", True))
        completion_id = f"chatcmpl-{uuid.uuid4().hex}"
        created = int(time.time())

        def chunks():
            for chunk in _gemini_stream(prompt, model):
                text = getattr(chunk, "text", None)
                if text:
                    yield text

        if not stream:
            answer = "".join(chunks())
            return JsonResponse({
                "id": completion_id, "object": "chat.completion", "created": created, "model": model,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}],
            })

        def events():
            for piece in chunks():
                packet = {
                    "id": completion_id, "object": "chat.completion.chunk", "created": created, "model": model,
                    "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}],
                }
                yield f"data: {json.dumps(packet, ensure_ascii=False)}\n\n"
            final = {
                "id": completion_id, "object": "chat.completion.chunk", "created": created, "model": model,
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            yield f"data: {json.dumps(final)}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingHttpResponse(events(), content_type="text/event-stream", headers={
            "Cache-Control": "no-cache", "X-Accel-Buffering": "no",
        })
    except TeachingSession.DoesNotExist:
        return JsonResponse({"error": "Teaching session not found."}, status=404)
    except Exception:
        logger.exception("Tavus custom LLM request failed")
        return JsonResponse({"error": "Teaching response generation failed."}, status=502)
