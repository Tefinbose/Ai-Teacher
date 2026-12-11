import os

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


def material_upload_path(instance: "Document", filename: str) -> str:
    """media/materials/<SUBJECT_CODE>/<lesson-id | general>/<filename>"""
    folder = f"lesson-{instance.lesson_id}" if instance.lesson_id else "general"
    return f"materials/{instance.subject.code}/{folder}/{filename}"


class QdrantCollection(models.Model):
    """Snapshot of a Qdrant collection (refreshed via the sync endpoint)."""

    class Health(models.TextChoices):
        GREEN = "Green", "Green"
        YELLOW = "Yellow", "Yellow"
        RED = "Red", "Red"
        UNKNOWN = "Unknown", "Unknown"

    name = models.CharField(max_length=120, unique=True)
    vectors = models.PositiveBigIntegerField(default=0)
    dimension = models.PositiveIntegerField(default=0)
    segments = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Health.choices, default=Health.UNKNOWN)
    last_synced = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Document(TimeStampedModel):
    """An uploaded lesson material / knowledge-base file."""

    class FileType(models.TextChoices):
        PDF = "pdf", "PDF"
        DOCX = "docx", "Word"
        TEXT = "text", "Text / Markdown"
        PPTX = "pptx", "PowerPoint"
        VIDEO = "video", "Video"
        AUDIO = "audio", "Audio"

    class Curriculum(models.TextChoices):
        SCERT = "SCERT", "Kerala SCERT / State Syllabus"
        CBSE = "CBSE", "CBSE"
        NCERT = "NCERT", "NCERT"
        OTHER = "OTHER", "Other"

    class ProcessingStatus(models.TextChoices):
        PROCESSING = "Processing", "Processing"
        READY = "Ready", "Ready (chunked, awaiting embedding)"
        INDEXED = "Indexed", "Indexed in Qdrant"
        STORED = "Stored", "Stored (not text-indexable yet)"
        FAILED = "Failed", "Failed"

    title = models.CharField(max_length=255)
    file = models.FileField(upload_to=material_upload_path, max_length=500)
    file_type = models.CharField(max_length=10, choices=FileType.choices)
    size_bytes = models.PositiveBigIntegerField(default=0)
    module_name = models.CharField(max_length=120, blank=True)
    subject = models.ForeignKey("curriculum.Subject", on_delete=models.CASCADE, related_name="documents")
    school = models.ForeignKey(
        "schools.School", on_delete=models.CASCADE, null=True, blank=True, related_name="knowledge_documents",
        help_text="Leave blank for shared/global curriculum material; set a school for school-specific material.",
    )
    curriculum = models.CharField(max_length=10, choices=Curriculum.choices, default=Curriculum.SCERT)
    lesson = models.ForeignKey(
        "curriculum.Lesson", on_delete=models.CASCADE, null=True, blank=True, related_name="documents"
    )
    collection = models.CharField(max_length=120, blank=True, help_text="Target Qdrant collection")
    status = models.CharField(
        max_length=12, choices=ProcessingStatus.choices, default=ProcessingStatus.PROCESSING
    )
    chunk_count = models.PositiveIntegerField(default=0)
    summary = models.TextField(blank=True, help_text="AI-generated summary of the document")
    key_topics = models.JSONField(default=list, blank=True, help_text="Main topics identified in the document")
    suggested_questions = models.JSONField(
        default=list, blank=True, help_text="Sample questions answerable strictly from this document"
    )
    analyzed_at = models.DateTimeField(null=True, blank=True)
    analyzed_by = models.CharField(max_length=100, blank=True)
    error = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def filename(self) -> str:
        return os.path.basename(self.file.name)


class DocumentChunk(models.Model):
    """A piece of extracted text, ready to be embedded and pushed to Qdrant."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    index = models.PositiveIntegerField()
    text = models.TextField()
    qdrant_point_id = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["document", "index"]
        constraints = [
            models.UniqueConstraint(fields=["document", "index"], name="unique_chunk_index"),
        ]

    def __str__(self):
        return f"{self.document} #{self.index}"

