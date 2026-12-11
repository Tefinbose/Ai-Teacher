from rest_framework import serializers

from .models import ClassAssessment, TeachingSession


class StartTeachingSessionSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    subject_id = serializers.IntegerField(min_value=1)
    lesson_id = serializers.IntegerField(min_value=1)
    language = serializers.ChoiceField(choices=[("en", "English"), ("ml", "Malayalam")], default="en")


class FinishTeachingSessionSerializer(serializers.Serializer):
    transcript = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    covered_concepts = serializers.ListField(child=serializers.CharField(max_length=200), required=False, default=list)
    summary = serializers.CharField(required=False, allow_blank=True, max_length=5000)


class AssessmentAnswerSerializer(serializers.Serializer):
    question_id = serializers.CharField(max_length=20)
    selected_option = serializers.IntegerField(min_value=0, max_value=3)


class SubmitAssessmentSerializer(serializers.Serializer):
    answers = AssessmentAnswerSerializer(many=True, allow_empty=False)

    def validate_answers(self, value):
        ids = [item["question_id"] for item in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Each question can be answered only once.")
        return value


class TeachingSessionSerializer(serializers.ModelSerializer):
    grade = serializers.IntegerField(source="subject.grade", read_only=True)
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    lesson_title = serializers.CharField(source="lesson.title", read_only=True)

    class Meta:
        model = TeachingSession
        fields = ["id", "public_id", "student", "subject", "subject_name", "grade", "lesson", "lesson_title", "language", "status", "tavus_conversation_id", "conversation_url", "transcript", "covered_concepts", "summary", "started_at", "ended_at", "created_at"]
        read_only_fields = fields


class ClassAssessmentSerializer(serializers.ModelSerializer):
    questions = serializers.SerializerMethodField()

    def get_questions(self, obj):
        # Never expose answer keys to the student-facing client.
        return [{key: value for key, value in question.items() if key != "correct_option"} for question in obj.questions]

    class Meta:
        model = ClassAssessment
        fields = ["id", "session", "questions", "answers", "score", "max_score", "feedback", "completed_at"]
        read_only_fields = ["id", "session", "questions", "score", "max_score", "feedback", "completed_at"]
