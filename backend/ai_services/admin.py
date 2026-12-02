from django.contrib import admin

from .models import AIModel, VoiceModel


@admin.register(AIModel)
class AIModelAdmin(admin.ModelAdmin):
    list_display = ["name", "model_id", "endpoint", "status", "latency_ms", "is_active", "last_checked"]
    list_filter = ["status", "is_active"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(VoiceModel)
class VoiceModelAdmin(admin.ModelAdmin):
    list_display = ["name", "type", "languages", "status", "latency_ms", "is_active", "last_checked"]
    list_filter = ["type", "status", "is_active"]
    prepopulated_fields = {"slug": ["name"]}

