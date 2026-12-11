from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from ai_services.piper_tts import synthesize_piper_speech
from curriculum.models import Lesson, Subject
from schools.models import School

from .models import Document, QdrantCollection
from .qa import analyze_document, answer_document_question
from .serializers import (
    DocumentAskSerializer,
    DocumentChunkSerializer,
    DocumentSerializer,
    DocumentUploadSerializer,
    QdrantCollectionSerializer,
)
from .services import create_documents, delete_document_vectors, process_document, qdrant_status, sync_qdrant_collections


class DocumentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Knowledge-base documents (lesson materials).

    Upload with POST (multipart): subject, lesson (optional), files (one or many).
    """

    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["subject", "school", "curriculum", "lesson", "status", "file_type", "collection", "module_name"]
    search_fields = ["title", "subject__name", "lesson__title", "module_name"]
    ordering_fields = ["created_at", "title", "chunk_count"]

    def get_queryset(self):
        return Document.objects.select_related("subject", "school", "lesson")

    @extend_schema(request={"multipart/form-data": DocumentUploadSerializer}, responses=DocumentSerializer(many=True))
    def create(self, request, *args, **kwargs):
        serializer = DocumentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        subject = get_object_or_404(Subject, pk=data["subject"])
        lesson = None
        if data.get("lesson"):
            lesson = get_object_or_404(Lesson, pk=data["lesson"], subject=subject)
        school = get_object_or_404(School, pk=data["school"]) if data.get("school") else None
        docs = create_documents(
            data["files"],
            subject=subject,
            school=school,
            curriculum=data.get("curriculum") or (school.curriculum if school else "SCERT"),
            lesson=lesson,
            user=request.user,
            module_name=data.get("module", ""),
            title=data.get("title", ""),
        )
        return Response(DocumentSerializer(docs, many=True, context={"request": request}).data, status=201)

    def perform_destroy(self, instance):
        try:
            delete_document_vectors(instance)
        except Exception:
            # Do not block admin deletion on a temporary vector-store outage; orphan cleanup can be retried.
            pass
        instance.file.delete(save=False)  # remove the file from disk too
        instance.delete()

    @action(detail=True, methods=["post"])
    def reprocess(self, request, pk=None):
        """Re-run text extraction / chunking / indexing."""
        doc = process_document(self.get_object())
        return Response(self.get_serializer(doc).data)

    @extend_schema(responses=DocumentChunkSerializer(many=True))
    @action(detail=True, methods=["get"])
    def chunks(self, request, pk=None):
        """Preview the extracted text chunks."""
        page = self.paginate_queryset(self.get_object().chunks.all())
        return self.get_paginated_response(DocumentChunkSerializer(page, many=True).data)

    @extend_schema(request=None, responses=DocumentSerializer)
    @action(detail=True, methods=["post"])
    def analyze(self, request, pk=None):
        """Analyse the document content using Qwen (summary, key topics, sample questions)."""
        doc = analyze_document(self.get_object())
        return Response(self.get_serializer(doc).data)

    @extend_schema(request=DocumentAskSerializer, responses=dict)
    @action(detail=True, methods=["post"])
    def ask(self, request, pk=None):
        """Ask a question strictly grounded in this document using Qwen, with Piper TTS on verified answers."""
        doc = self.get_object()
        serializer = DocumentAskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = answer_document_question(
            doc,
            question=serializer.validated_data["question"],
            history=serializer.validated_data.get("history") or [],
        )
        if not result["ok"]:
            return Response(result, status=status.HTTP_502_BAD_GATEWAY)

        # Convert verified answers into speech using Piper TTS
        if result.get("verified") and serializer.validated_data.get("tts", True):
            tts_res = synthesize_piper_speech(result["reply"])
            if tts_res["ok"]:
                result["audio_base64"] = tts_res["audio_base64"]
                result["audio_mime"] = tts_res["mime_type"]
                result["tts_voice"] = tts_res["voice"]
                result["tts_latency_ms"] = tts_res["latency_ms"]
            else:
                result["tts_error"] = tts_res["error"]

        return Response(result)


class QdrantCollectionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = QdrantCollection.objects.all()
    serializer_class = QdrantCollectionSerializer
    search_fields = ["name"]

    @action(detail=False, methods=["post"])
    def sync(self, request):
        """Refresh collection stats from the live Qdrant server."""
        try:
            collections = sync_qdrant_collections()
        except ConnectionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(QdrantCollectionSerializer(collections, many=True).data)


@extend_schema(responses=dict)
@api_view(["GET"])
def knowledge_status(request):
    """Qdrant server health + local document stats."""
    by_status = {s: Document.objects.filter(status=s).count() for s in Document.ProcessingStatus.values}
    return Response(
        {
            "qdrant": qdrant_status(),
            "collections": QdrantCollection.objects.count(),
            "total_vectors": sum(QdrantCollection.objects.values_list("vectors", flat=True)),
            "documents": Document.objects.count(),
            "documents_by_status": by_status,
        }
    )

