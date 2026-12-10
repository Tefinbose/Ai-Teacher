from rest_framework import serializers

from .models import AIModel, VoiceModel

HEALTH_FIELDS = ["status", "latency_ms", "last_checked", "last_error"]


class AIModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIModel
        fields = [
            "id", "name", "slug", "model_id", "version", "role", "endpoint", "context_window", "is_active",
            "status", "latency_ms", "requests_today", "uptime", "gpu_usage", "last_checked", "last_error",
            "created_at", "updated_at",
        ]
        read_only_fields = HEALTH_FIELDS


class VoiceModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = VoiceModel
        fields = [
            "id", "name", "slug", "type", "languages", "endpoint", "is_active",
            "status", "latency_ms", "usage_today", "last_checked", "last_error", "created_at", "updated_at",
        ]
        read_only_fields = HEALTH_FIELDS


class TestPromptSerializer(serializers.Serializer):
    prompt = serializers.CharField(max_length=4000)
    max_tokens = serializers.IntegerField(default=300, min_value=1, max_value=4096)


class PiperSpeakSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=4000)
    voice = serializers.CharField(required=False, allow_blank=True, max_length=100)

