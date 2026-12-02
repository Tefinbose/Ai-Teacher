from django.db import models
from django.utils.text import slugify

from common.models import GRADE_CHOICES, Status, TimeStampedModel


class Subject(TimeStampedModel):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True, help_text="e.g. MATH8")
    grade = models.PositiveSmallIntegerField(choices=GRADE_CHOICES)
    description = models.TextField(blank=True)
    qdrant_collection = models.CharField(
        max_length=120,
        blank=True,
        help_text="Qdrant collection for this subject's materials. Auto-filled as curriculum_<name>.",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["grade", "name"]
        constraints = [
            models.UniqueConstraint(fields=["name", "grade"], name="unique_subject_per_grade"),
        ]

    def save(self, *args, **kwargs):
        if not self.qdrant_collection:
            # One collection per subject (all grades); grade is stored in each point's payload.
            self.qdrant_collection = f"curriculum_{slugify(self.name).replace('-', '_')}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} (Grade {self.grade})"


class Lesson(TimeStampedModel):
    class LessonStatus(models.TextChoices):
        DRAFT = "Draft", "Draft"
        PUBLISHED = "Published", "Published"

    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField(max_length=200)
    order = models.PositiveIntegerField(default=1, help_text="Position of the lesson within the subject")
    description = models.TextField(blank=True)
    objectives = models.TextField(blank=True, help_text="Learning objectives, one per line")
    duration_minutes = models.PositiveIntegerField(default=30)
    status = models.CharField(max_length=10, choices=LessonStatus.choices, default=LessonStatus.DRAFT)

    class Meta:
        ordering = ["subject", "order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["subject", "title"], name="unique_lesson_title_per_subject"),
        ]

    def __str__(self):
        return f"{self.subject.code} · {self.order}. {self.title}"

