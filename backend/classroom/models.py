import uuid

from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel


class StudentLearningProfile(TimeStampedModel):
    student = models.OneToOneField("schools.Student", on_delete=models.CASCADE, related_name="learning_profile")
    preferred_language = models.CharField(max_length=5, default="en", choices=[("en", "English"), ("ml", "Malayalam")])
    strengths = models.JSONField(default=list, blank=True)
    needs_review = models.JSONField(default=list, blank=True)
    mastered_concepts = models.JSONField(default=list, blank=True)
    learning_notes = models.TextField(blank=True)

    def __str__(self):
        return f"Learning profile: {self.student.name}"


class TeachingSession(TimeStampedModel):
    class Status(models.TextChoices):
        CREATED = "Created", "Created"
        ACTIVE = "Active", "Active"
        COMPLETED = "Completed", "Completed"
        FAILED = "Failed", "Failed"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    student = models.ForeignKey("schools.Student", on_delete=models.PROTECT, related_name="teaching_sessions")
    subject = models.ForeignKey("curriculum.Subject", on_delete=models.PROTECT, related_name="teaching_sessions")
    lesson = models.ForeignKey("curriculum.Lesson", on_delete=models.PROTECT, related_name="teaching_sessions")
    language = models.CharField(max_length=5, default="en", choices=[("en", "English"), ("ml", "Malayalam")])
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CREATED)
    tavus_conversation_id = models.CharField(max_length=120, blank=True)
    conversation_url = models.URLField(blank=True)
    transcript = models.JSONField(default=list, blank=True)
    covered_concepts = models.JSONField(default=list, blank=True)
    summary = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def grade(self):
        return self.subject.grade

    def mark_active(self, conversation_id: str, url: str):
        self.tavus_conversation_id = conversation_id
        self.conversation_url = url
        self.status = self.Status.ACTIVE
        self.started_at = timezone.now()
        self.save(update_fields=["tavus_conversation_id", "conversation_url", "status", "started_at", "updated_at"])


class ClassAssessment(TimeStampedModel):
    session = models.OneToOneField(TeachingSession, on_delete=models.CASCADE, related_name="assessment")
    questions = models.JSONField(default=list, blank=True)
    answers = models.JSONField(default=list, blank=True)
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    max_score = models.PositiveSmallIntegerField(default=0)
    feedback = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Assessment for {self.session}"
