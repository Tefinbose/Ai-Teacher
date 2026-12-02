"""Health checks and test prompts for AI / voice services."""

from django.utils import timezone

from common.http import http_json, status_from_result

from .models import AIModel, VoiceModel


def check_ai_model(model: AIModel) -> AIModel:
    """GET {endpoint}/models — supported by vLLM, Ollama (/v1), llama.cpp server, etc."""
    result = http_json(f"{model.endpoint.rstrip('/')}/models", timeout=5)
    model.status = status_from_result(result)
    model.latency_ms = result.latency_ms if result.ok else 0
    model.last_error = result.error
    model.last_checked = timezone.now()
    model.save(update_fields=["status", "latency_ms", "last_error", "last_checked", "updated_at"])
    return model


def check_voice_model(model: VoiceModel) -> VoiceModel:
    if not model.endpoint:
        model.last_error = "No endpoint configured"
        model.last_checked = timezone.now()
        model.save(update_fields=["last_error", "last_checked", "updated_at"])
        return model
    result = http_json(model.endpoint, timeout=5)
    model.status = status_from_result(result)
    model.latency_ms = result.latency_ms if result.ok else 0
    model.last_error = result.error
    model.last_checked = timezone.now()
    model.save(update_fields=["status", "latency_ms", "last_error", "last_checked", "updated_at"])
    return model


def test_prompt(model: AIModel, prompt: str, max_tokens: int = 300) -> dict:
    """Send a single chat message to the model (OpenAI-compatible /chat/completions)."""
    result = http_json(
        f"{model.endpoint.rstrip('/')}/chat/completions",
        method="POST",
        payload={
            "model": model.model_id,
            "messages": [
                {"role": "system", "content": "You are a friendly AI teacher for school students."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": max_tokens,
        },
        timeout=60,
    )
    if not result.ok:
        return {"ok": False, "error": result.error, "latency_ms": result.latency_ms}

    try:
        reply = result.data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return {"ok": False, "error": "Unexpected response format", "raw": result.data}

    AIModel.objects.filter(pk=model.pk).update(requests_today=model.requests_today + 1)
    return {"ok": True, "reply": reply, "latency_ms": result.latency_ms, "usage": result.data.get("usage")}

