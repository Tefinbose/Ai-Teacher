from django.db import models


class TimeStampedModel(models.Model):
    """Adds created_at / updated_at to any model."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Status(models.TextChoices):
    ACTIVE = "Active", "Active"
    INACTIVE = "Inactive", "Inactive"


class ServiceStatus(models.TextChoices):
    """Health status for AI / voice / vector services."""

    ONLINE = "Online", "Online"
    DEGRADED = "Degraded", "Degraded"
    OFFLINE = "Offline", "Offline"
    UNKNOWN = "Unknown", "Unknown"


GRADE_CHOICES = [(g, f"Grade {g}") for g in range(1, 13)]

