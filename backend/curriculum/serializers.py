from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from knowledge.serializers import DocumentSerializer

from .models import Lesson, Subject


class SubjectSerializer(serializers.ModelSerializer):
    lesson_count = serializers.IntegerField(read_only=True)
    document_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Subject
        fields = [
            "id", "name", "code", "grade", "description", "qdrant_collection", "status",
            "lesson_count", "document_count", "created_at", "updated_at",
        ]
        extra_kwargs = {"qdrant_collection": {"required": False}}


class LessonSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    grade = serializers.IntegerField(source="subject.grade", read_only=True)
    material_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Lesson
        fields = [
            "id", "subject", "subject_name", "grade", "title", "order", "description", "objectives",
            "duration_minutes", "status", "material_count", "created_at", "updated_at",
        ]


class LessonDetailSerializer(LessonSerializer):
    """Lesson + its uploaded materials."""

    materials = serializers.SerializerMethodField()

    class Meta(LessonSerializer.Meta):
        fields = LessonSerializer.Meta.fields + ["materials"]

    @extend_schema_field(DocumentSerializer(many=True))
    def get_materials(self, obj):
        return DocumentSerializer(obj.documents.all(), many=True, context=self.context).data


class LessonCSVImportSerializer(serializers.Serializer):
    file = serializers.FileField(help_text="PDF syllabus/lesson file (or CSV)")
    subject_name = serializers.CharField(required=False, allow_blank=True, max_length=120)
    subject_code = serializers.CharField(required=False, allow_blank=True, max_length=20)
    grade = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=12)
    lesson_status = serializers.ChoiceField(
        choices=[("Published", "Published"), ("Draft", "Draft")],
        required=False,
        default="Published",
    )
    use_ai = serializers.BooleanField(required=False, default=False)


class UploadFilesSerializer(serializers.Serializer):
    files = serializers.ListField(child=serializers.FileField(), allow_empty=False)
