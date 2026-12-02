import csv
import io

from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from knowledge.serializers import DocumentSerializer
from knowledge.services import create_documents

from .models import Lesson, Subject
from .serializers import (
    LessonCSVImportSerializer,
    LessonDetailSerializer,
    LessonSerializer,
    SubjectSerializer,
    UploadFilesSerializer,
)


class SubjectViewSet(viewsets.ModelViewSet):
    serializer_class = SubjectSerializer
    filterset_fields = ["grade", "status"]
    search_fields = ["name", "code"]
    ordering_fields = ["name", "grade", "created_at"]

    def get_queryset(self):
        return Subject.objects.annotate(
            lesson_count=Count("lessons", distinct=True),
            document_count=Count("documents", distinct=True),
        ).order_by("grade", "name")

    @extend_schema(request={"multipart/form-data": LessonCSVImportSerializer})
    @action(detail=True, methods=["post"], url_path="import-lessons", parser_classes=[MultiPartParser, FormParser])
    def import_lessons(self, request, pk=None):
        """Bulk create/update lessons for this subject from a CSV file.

        Columns: title (required), order, duration_minutes, status (Draft/Published),
        description, objectives. Existing lessons with the same title are updated.
        """
        subject = self.get_object()
        serializer = LessonCSVImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            text = serializer.validated_data["file"].read().decode("utf-8-sig")
        except UnicodeDecodeError:
            return Response({"detail": "CSV must be UTF-8 encoded."}, status=status.HTTP_400_BAD_REQUEST)

        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or "title" not in [f.strip().lower() for f in reader.fieldnames]:
            return Response({"detail": "CSV needs a 'title' column."}, status=status.HTTP_400_BAD_REQUEST)

        created, updated, errors = 0, 0, []
        next_order = (subject.lessons.order_by("-order").values_list("order", flat=True).first() or 0) + 1
        valid_status = {s.value.lower(): s.value for s in Lesson.LessonStatus}

        for line_no, raw in enumerate(reader, start=2):  # line 1 is the header
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
            title = row.get("title", "")
            if not title:
                errors.append({"line": line_no, "error": "Missing title"})
                continue
            try:
                order = int(row["order"]) if row.get("order") else next_order
                duration = int(row["duration_minutes"]) if row.get("duration_minutes") else 30
            except ValueError:
                errors.append({"line": line_no, "error": "order/duration_minutes must be numbers"})
                continue
            lesson_status = valid_status.get(row.get("status", "draft").lower())
            if not lesson_status:
                errors.append({"line": line_no, "error": "status must be Draft or Published"})
                continue

            _, was_created = Lesson.objects.update_or_create(
                subject=subject,
                title=title,
                defaults={
                    "order": order,
                    "duration_minutes": duration,
                    "status": lesson_status,
                    "description": row.get("description", ""),
                    "objectives": row.get("objectives", ""),
                },
            )
            created += was_created
            updated += not was_created
            next_order = max(next_order, order + 1)

        return Response({"created": created, "updated": updated, "errors": errors})

    @extend_schema(request={"multipart/form-data": UploadFilesSerializer}, responses=DocumentSerializer(many=True))
    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def upload(self, request, pk=None):
        """Upload subject-level materials (e.g. full textbook) not tied to a single lesson."""
        subject = self.get_object()
        serializer = UploadFilesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        docs = create_documents(serializer.validated_data["files"], subject=subject, user=request.user)
        return Response(DocumentSerializer(docs, many=True, context={"request": request}).data, status=201)


class LessonViewSet(viewsets.ModelViewSet):
    filterset_fields = ["subject", "subject__grade", "status"]
    search_fields = ["title", "subject__name", "description"]
    ordering_fields = ["order", "title", "created_at"]

    def get_queryset(self):
        return (
            Lesson.objects.select_related("subject")
            .annotate(material_count=Count("documents"))
            .order_by("subject__grade", "subject__name", "order", "id")
        )

    def get_serializer_class(self):
        return LessonDetailSerializer if self.action == "retrieve" else LessonSerializer

    @extend_schema(request={"multipart/form-data": UploadFilesSerializer}, responses=DocumentSerializer(many=True))
    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def upload(self, request, pk=None):
        """Upload one or more files for this lesson. Text is extracted and chunked right away."""
        lesson = self.get_object()
        serializer = UploadFilesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        docs = create_documents(
            serializer.validated_data["files"], subject=lesson.subject, lesson=lesson, user=request.user
        )
        return Response(DocumentSerializer(docs, many=True, context={"request": request}).data, status=201)
