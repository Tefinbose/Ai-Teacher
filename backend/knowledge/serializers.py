from rest_framework import serializers

from .models import Document, DocumentChunk, QdrantCollection


class QdrantCollectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = QdrantCollection
        fields = ["id", "name", "vectors", "dimension", "segments", "status", "last_synced"]
        read_only_fields = ["last_synced"]


class DocumentSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    grade = serializers.IntegerField(source="subject.grade", read_only=True)
    lesson_title = serializers.CharField(source="lesson.title", read_only=True, default=None)
    filename = serializers.CharField(read_only=True)

    class Meta:
        model = Document
        fields = [
            "id", "title", "file", "filename", "file_type", "size_bytes", "subject", "subject_name",
            "grade", "curriculum", "module_name", "lesson", "lesson_title", "collection", "status",
            "chunk_count", "error", "created_at", "updated_at",
        ]
        read_only_fields = [
            "file", "file_type", "size_bytes", "collection", "status", "chunk_count", "error",
        ]

    def validate(self, attrs):
        lesson = attrs.get("lesson", getattr(self.instance, "lesson", None))
        subject = attrs.get("subject", getattr(self.instance, "subject", None))
        if lesson and subject and lesson.subject_id != subject.id:
            raise serializers.ValidationError({"lesson": "Lesson does not belong to this subject."})
        return attrs


class DocumentUploadSerializer(serializers.Serializer):
    """POST /api/documents/ (multipart)."""

    subject = serializers.IntegerField()
    curriculum = serializers.ChoiceField(
        choices=[("SCERT", "SCERT"), ("CBSE", "CBSE"), ("NCERT", "NCERT"), ("OTHER", "Other")],
        required=False,
        default="SCERT",
    )
    lesson = serializers.IntegerField(required=False, allow_null=True)
    module = serializers.CharField(required=False, allow_blank=True, max_length=120)
    title = serializers.CharField(required=False, allow_blank=True, max_length=255)
    files = serializers.ListField(child=serializers.FileField(), allow_empty=False)


class DocumentChunkSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentChunk
        fields = ["id", "index", "text", "qdrant_point_id"]
