from django.contrib import admin

from .models import ClassAssessment, StudentLearningProfile, TeachingSession


@admin.register(StudentLearningProfile)
class StudentLearningProfileAdmin(admin.ModelAdmin):
    list_display = ["student", "preferred_language", "updated_at"]
    search_fields = ["student__name", "student__email"]


@admin.register(TeachingSession)
class TeachingSessionAdmin(admin.ModelAdmin):
    list_display = ["student", "subject", "lesson", "status", "language", "started_at", "ended_at"]
    list_filter = ["status", "language", "subject__grade", "subject"]
    search_fields = ["student__name", "lesson__title", "tavus_conversation_id"]
    readonly_fields = ["public_id", "tavus_conversation_id", "conversation_url", "transcript"]


@admin.register(ClassAssessment)
class ClassAssessmentAdmin(admin.ModelAdmin):
    list_display = ["session", "score", "max_score", "completed_at"]
    readonly_fields = ["questions", "answers"]
