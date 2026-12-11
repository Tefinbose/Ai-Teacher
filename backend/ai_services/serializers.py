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



class TeachingAskSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    grade = serializers.IntegerField(min_value=1, max_value=12)
    language = serializers.ChoiceField(choices=[("en", "English"), ("ml", "Malayalam")], default="en")
    subject = serializers.CharField(required=False, allow_blank=True, max_length=120)
    lesson = serializers.CharField(required=False, allow_blank=True, max_length=200)
    subject_id = serializers.IntegerField(required=False, min_value=1)
    lesson_id = serializers.IntegerField(required=False, min_value=1)
    student_id = serializers.IntegerField(required=False, min_value=1)
    school_id = serializers.IntegerField(required=False, min_value=1)
    history = serializers.ListField(
        child=serializers.DictField(), required=False, allow_empty=True, max_length=10
    )

    def validate_history(self, value):
        cleaned = []
        for item in value:
            role = item.get("role")
            content = item.get("content")
            if role not in {"user", "assistant"} or not isinstance(content, str) or not content.strip():
                raise serializers.ValidationError("Each history item needs role=user/assistant and non-empty content.")
            if len(content) > 4000:
                raise serializers.ValidationError("Conversation messages must be 4000 characters or fewer.")
            cleaned.append({"role": role, "content": content.strip()})
        return cleaned
