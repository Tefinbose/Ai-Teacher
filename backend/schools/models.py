from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from common.models import GRADE_CHOICES, Status, TimeStampedModel


class School(TimeStampedModel):
    class Curriculum(models.TextChoices):
        SCERT = "SCERT", "Kerala SCERT / State Syllabus"
        CBSE = "CBSE", "CBSE"
        NCERT = "NCERT", "NCERT"
        OTHER = "OTHER", "Other"

    name = models.CharField(max_length=200, unique=True)
    curriculum = models.CharField(max_length=10, choices=Curriculum.choices, default=Curriculum.SCERT)
    city = models.CharField(max_length=100, blank=True)
    principal = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Teacher(TimeStampedModel):
    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30, blank=True)
    school = models.ForeignKey(School, on_delete=models.PROTECT, related_name="teachers")
    subject = models.ForeignKey(
        "curriculum.Subject", on_delete=models.SET_NULL, null=True, blank=True, related_name="teachers"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ClassRoom(TimeStampedModel):
    name = models.CharField(max_length=50, help_text="e.g. 8-A")
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="classes")
    grade = models.PositiveSmallIntegerField(choices=GRADE_CHOICES)
    class_teacher = models.ForeignKey(
        Teacher, on_delete=models.SET_NULL, null=True, blank=True, related_name="classes"
    )

    class Meta:
        ordering = ["school__name", "grade", "name"]
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="unique_class_per_school"),
        ]
        verbose_name = "class"
        verbose_name_plural = "classes"

    def __str__(self):
        return f"{self.name} ({self.school})"


class Student(TimeStampedModel):
    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    school = models.ForeignKey(School, on_delete=models.PROTECT, related_name="students")
    classroom = models.ForeignKey(
        ClassRoom, on_delete=models.SET_NULL, null=True, blank=True, related_name="students"
    )
    grade = models.PositiveSmallIntegerField(choices=GRADE_CHOICES)
    progress = models.PositiveSmallIntegerField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)], help_text="Overall progress %"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


def get_default_school() -> School:
    """Return or create the single default State Board (SCERT) school for B2C students."""
    school, _ = School.objects.get_or_create(
        name="State Board",
        defaults={"curriculum": School.Curriculum.SCERT, "status": Status.ACTIVE},
    )
    if school.curriculum != School.Curriculum.SCERT:
        school.curriculum = School.Curriculum.SCERT
        school.save(update_fields=["curriculum", "updated_at"])
    return school

