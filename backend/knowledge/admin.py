from django.contrib import admin

from .models import Document, DocumentChunk, QdrantCollection
from .services import process_document


@admin.register(QdrantCollection)
class QdrantCollectionAdmin(admin.ModelAdmin):
    list_display = ["name", "vectors", "dimension", "segments", "status", "last_synced"]


class DocumentChunkInline(admin.TabularInline):
    model = DocumentChunk
    extra = 0
    fields = ["index", "text", "qdrant_point_id"]
    readonly_fields = fields
    can_delete = False
    show_change_link = False


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "subject", "school", "module_name", "lesson", "file_type", "status", "chunk_count", "created_at"]
    list_filter = ["status", "file_type", "subject", "school", "curriculum"]
    search_fields = ["title"]
    readonly_fields = ["file_type", "size_bytes", "status", "chunk_count", "error", "collection"]
    inlines = [DocumentChunkInline]
    actions = ["reprocess"]

    @admin.action(description="Re-process selected documents")
    def reprocess(self, request, queryset):
        for doc in queryset:
            process_document(doc)
        self.message_user(request, f"Re-processed {queryset.count()} document(s).")

