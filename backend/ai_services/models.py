from django.db import models

from common.models import ServiceStatus, TimeStampedModel


class AIModel(TimeStampedModel):
    """An LLM served behind an OpenAI-compatible API (vLLM, Ollama, llama.cpp, TGI...)."""

    name = models.CharField(max_length=100, help_text="Display name, e.g. Mistral")
    slug = models.SlugField(unique=True)
    model_id = models.CharField(max_length=150, help_text="Model name sent to the API, e.g. mistral-7b-instruct")
    version = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=200, blank=True, help_text="What the AI Teacher uses it for")
    endpoint = models.URLField(help_text="Base URL of the OpenAI-compatible API, e.g. http://localhost:8001/v1")
    context_window = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)

    # Health / usage (updated by the check endpoint or your monitoring)
    status = models.CharField(max_length=10, choices=ServiceStatus.choices, default=ServiceStatus.UNKNOWN)
    latency_ms = models.PositiveIntegerField(default=0)
    requests_today = models.PositiveIntegerField(default=0)
    uptime = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    gpu_usage = models.PositiveSmallIntegerField(default=0, help_text="%")
    last_checked = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "AI model"

    def __str__(self):
        return self.name


class VoiceModel(TimeStampedModel):
    class VoiceType(models.TextChoices):
        STT = "Speech-to-Text", "Speech-to-Text"
        TTS = "Text-to-Speech", "Text-to-Speech"

    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    type = models.CharField(max_length=20, choices=VoiceType.choices)
    languages = models.CharField(max_length=200, blank=True, help_text="Comma separated, e.g. EN, HI, TA")
    endpoint = models.URLField(blank=True, help_text="Health-check URL of the voice service")
    is_active = models.BooleanField(default=True)

    status = models.CharField(max_length=10, choices=ServiceStatus.choices, default=ServiceStatus.UNKNOWN)
    latency_ms = models.PositiveIntegerField(default=0)
    usage_today = models.PositiveIntegerField(default=0)
    last_checked = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)

    class Meta:
        ordering = ["type", "name"]

    def __str__(self):
        return f"{self.name} ({self.type})"

