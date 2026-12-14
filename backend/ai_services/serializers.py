from rest_framework import serializers


class TeachingAskSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    grade = serializers.IntegerField(min_value=1, max_value=12)
    language = serializers.ChoiceField(choices=[("en", "English"), ("ml", "Malayalam")], default="en")
    subject = serializers.CharField(required=False, allow_blank=True, max_length=120)
    lesson = serializers.CharField(required=False, allow_blank=True, max_length=200)
    subject_id = serializers.IntegerField(required=False, min_value=1)
    lesson_id = serializers.IntegerField(required=False, min_value=1)
    student_id = serializers.IntegerField(required=False, min_value=1)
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
