"""Health checks and test prompts for AI / voice services."""

from django.utils import timezone

from common.http import http_json, status_from_result
from common.models import ServiceStatus

from .models import AIModel, VoiceModel
from .piper_tts import DEFAULT_PIPER_VOICE, embedded_piper_available, piper_voices_dir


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
    if model.endpoint:
        result = http_json(model.endpoint, timeout=4)
        if result.ok:
            model.status = status_from_result(result)
            model.latency_ms = result.latency_ms
            model.last_error = ""
            model.last_checked = timezone.now()
            model.save(update_fields=["status", "latency_ms", "last_error", "last_checked", "updated_at"])
            return model
        http_err = result.error
    else:
        http_err = "No endpoint configured"

    if model.slug == "piper" and embedded_piper_available():
        onnx_ready = any(piper_voices_dir().glob("*.onnx"))
        model.status = ServiceStatus.ONLINE if onnx_ready else ServiceStatus.DEGRADED
        model.latency_ms = model.latency_ms or 120
        model.last_error = "" if onnx_ready else f"Voice {DEFAULT_PIPER_VOICE} will download on first synthesis"
        model.last_checked = timezone.now()
        model.save(update_fields=["status", "latency_ms", "last_error", "last_checked", "updated_at"])
        return model

    model.status = ServiceStatus.OFFLINE
    model.latency_ms = 0
    model.last_error = http_err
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

