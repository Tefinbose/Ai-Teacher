from django.contrib import admin

from .models import Lesson, Subject


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 0
    fields = ["order", "title", "duration_minutes", "status"]


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "grade", "qdrant_collection", "status"]
    list_filter = ["grade", "status"]
    search_fields = ["name", "code"]
    inlines = [LessonInline]


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ["title", "subject", "order", "duration_minutes", "status"]
    list_filter = ["status", "subject"]
    search_fields = ["title", "subject__name"]

