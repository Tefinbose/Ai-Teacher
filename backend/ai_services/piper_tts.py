"""Piper Text-to-Speech integration (external Piper HTTP service or embedded piper-tts ONNX)."""

import base64
import io
import json
import logging
import os
import threading
import time
import urllib.parse
import urllib.request
import wave
from pathlib import Path

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from common.models import ServiceStatus

from .models import VoiceModel

logger = logging.getLogger(__name__)

DEFAULT_PIPER_VOICE = "en_US-lessac-medium"
_voice_lock = threading.Lock()
_cached_voice: tuple[str, object] | None = None


def piper_voices_dir() -> Path:
    path = Path(settings.MEDIA_ROOT) / "piper_voices"
    path.mkdir(parents=True, exist_ok=True)
    return path


def embedded_piper_available() -> bool:
    try:
        import piper.voice  # noqa: F401

        return True
    except ImportError:
        return False


def _load_embedded_voice(voice_name: str):
    global _cached_voice
    with _voice_lock:
        if _cached_voice and _cached_voice[0] == voice_name:
            return _cached_voice[1]

        from piper.download_voices import download_voice
        from piper.voice import PiperVoice

        voices_dir = piper_voices_dir()
        onnx_path = voices_dir / f"{voice_name}.onnx"
        if not onnx_path.exists():
            download_voice(voice_name, voices_dir)

        voice = PiperVoice.load(onnx_path, download_dir=voices_dir)
        _cached_voice = (voice_name, voice)
        return voice


def _try_http_piper(piper_record: VoiceModel | None, text: str) -> tuple[bytes | None, int]:
    """Try calling an external Piper HTTP server if one is configured and reachable."""
    endpoint = (os.getenv("PIPER_HTTP_URL") or (piper_record.endpoint if piper_record else "")).strip()
    if not endpoint:
        return None, 0

    parsed = urllib.parse.urlparse(endpoint)
    if not parsed.scheme or not parsed.netloc:
        return None, 0
    origin = f"{parsed.scheme}://{parsed.netloc}"

    for path in ("/api/tts", "/synthesize", "/"):
        url = f"{origin}{path}"
        req = urllib.request.Request(
            url,
            data=json.dumps({"text": text}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "audio/wav"},
            method="POST",
        )
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                ctype = (resp.headers.get("Content-Type") or "").lower()
                raw = resp.read()
                latency = int((time.perf_counter() - start) * 1000)
                if raw and ("audio" in ctype or raw[:4] == b"RIFF"):
                    return raw, latency
        except Exception:
            continue
    return None, 0


def synthesize_piper_speech(text: str, voice_name: str | None = None) -> dict:
    """Convert `text` into natural-sounding WAV audio using Piper TTS.

    Returns:
      {"ok": True, "wav_bytes": bytes, "audio_base64": str, "mime_type": "audio/wav", "latency_ms": int, "voice": str}
      or {"ok": False, "error": str}
    """
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return {"ok": False, "error": "Empty text cannot be synthesized."}

    selected_voice = (voice_name or os.getenv("PIPER_VOICE") or DEFAULT_PIPER_VOICE).strip()
    piper_record = VoiceModel.objects.filter(slug="piper", is_active=True).first()

    # 1. Try external Piper HTTP server first if running
    wav_bytes, latency_ms = _try_http_piper(piper_record, cleaned)
    used_voice = selected_voice

    # 2. Fall back to embedded piper-tts ONNX engine
    if wav_bytes is None:
        if not embedded_piper_available():
            return {"ok": False, "error": "Piper TTS is neither reachable via HTTP nor installed locally."}
        start = time.perf_counter()
        try:
            voice = _load_embedded_voice(selected_voice)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wav_file:
                voice.synthesize_wav(cleaned, wav_file)
            wav_bytes = buf.getvalue()
            latency_ms = int((time.perf_counter() - start) * 1000)
        except Exception as exc:
            logger.exception("Piper TTS synthesis failed")
            if piper_record:
                VoiceModel.objects.filter(pk=piper_record.pk).update(
                    status=ServiceStatus.OFFLINE,
                    last_error=str(exc)[:500],
                    last_checked=timezone.now(),
                )
            return {"ok": False, "error": f"Piper TTS error: {exc}"}

    if piper_record:
        VoiceModel.objects.filter(pk=piper_record.pk).update(
            status=ServiceStatus.ONLINE,
            latency_ms=latency_ms,
            last_error="",
            last_checked=timezone.now(),
            usage_today=F("usage_today") + 1,
        )

    return {
        "ok": True,
        "wav_bytes": wav_bytes,
        "audio_base64": base64.b64encode(wav_bytes).decode("ascii"),
        "mime_type": "audio/wav",
        "latency_ms": latency_ms,
        "voice": used_voice,
    }

