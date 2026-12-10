import csv
import io

from django.db import DataError, DatabaseError, IntegrityError, close_old_connections, transaction
from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from knowledge.serializers import DocumentSerializer
from knowledge.services import create_documents

from .models import Lesson, Subject
from .pdf_import import import_curriculum_from_pdf, import_subject_lessons_from_pdf
from .serializers import (
    LessonCSVImportSerializer,
    LessonDetailSerializer,
    LessonSerializer,
    SubjectSerializer,
    UploadFilesSerializer,
)


def _read_csv(upload) -> tuple[list[str], list[dict]]:
    """Parse an uploaded CSV (UTF-8 or UTF-16) and return (headers, rows), or raise ValueError."""
    raw_bytes = upload.read()
    text = None
    for encoding in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            decoded = raw_bytes.decode(encoding)
            if "\x00" not in decoded:
                text = decoded
                break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("CSV must be UTF-8 (or UTF-16) encoded text — if this is an .xlsx Excel workbook, save it as CSV first.")

    try:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise ValueError("CSV file is empty.")
        reader.fieldnames = [(f or "").strip().lower() for f in reader.fieldnames]
        rows = list(reader)
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV file: {exc}") from exc

    return reader.fieldnames, rows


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

    @extend_schema(request={"multipart/form-data": LessonCSVImportSerializer}, responses=dict)
    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser, FormParser])
    def import_subjects(self, request):
        """Bulk create/update subjects AND their lessons from one CSV.

        Columns: subject_code (required), subject_name, grade, subject_description,
        lesson_title, lesson_order, duration_minutes, lesson_status, lesson_description, objectives.
        A row without lesson_title only creates/updates the subject.
        Subjects are matched by code; lessons by (subject, title).
        """
        close_old_connections()
        serializer = LessonCSVImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uploaded = serializer.validated_data["file"]

        if (uploaded.name or "").lower().endswith(".pdf"):
            try:
                result = import_curriculum_from_pdf(
                    uploaded,
                    subject_name=serializer.validated_data.get("subject_name") or "",
                    subject_code=serializer.validated_data.get("subject_code") or "",
                    grade=serializer.validated_data.get("grade"),
                    lesson_status=serializer.validated_data.get("lesson_status") or "Published",
                    use_ai=serializer.validated_data.get("use_ai", False),
                    user=request.user,
                )
            except ValueError as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            return Response(result)

        try:
            fieldnames, raw_rows = _read_csv(uploaded)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        if "subject_code" not in fieldnames:
            found = ", ".join(f for f in fieldnames if f) or "none"
            return Response(
                {"detail": f"CSV needs a 'subject_code' column (found columns: {found})."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        valid_status = {s.value.lower(): s.value for s in Lesson.LessonStatus}
        stats = {"subjects_created": 0, "subjects_updated": 0, "lessons_created": 0, "lessons_updated": 0}
        errors = []
        seen_subjects: dict[str, Subject] = {}
        next_order: dict[int, int] = {}

        for line_no, raw in enumerate(raw_rows, start=2):
            row = {k: (v if isinstance(v, str) else "").strip() for k, v in raw.items() if k}
            code = row.get("subject_code", "").upper()
            if not code:
                errors.append({"line": line_no, "error": "Missing subject_code"})
                continue
            if len(code) > 20:
                errors.append({"line": line_no, "error": f"subject_code '{code[:24]}…' exceeds 20 characters (use a short code like ENV8)"})
                continue

            # ---- Subject (first time we see this code in the file) ----
            subject = seen_subjects.get(code)
            if subject is None:
                try:
                    existing = Subject.objects.filter(code=code).first()
                except DatabaseError as exc:
                    return Response({"detail": f"Database connection error: {exc}"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

                name = (row.get("subject_name") or (existing.name if existing else ""))[:120]
                grade_raw = row.get("grade", "").lower().replace("grade", "").strip()
                if not name:
                    errors.append({"line": line_no, "error": f"New subject {code} needs subject_name"})
                    continue
                try:
                    grade = int(grade_raw) if grade_raw else (existing.grade if existing else None)
                except ValueError:
                    grade = None
                if grade is None or not 1 <= grade <= 12:
                    errors.append({"line": line_no, "error": f"Subject {code} needs a grade between 1 and 12"})
                    continue
                defaults = {"name": name, "grade": grade}
                if row.get("subject_description"):
                    defaults["description"] = row["subject_description"]
                try:
                    with transaction.atomic():
                        subject, created = Subject.objects.update_or_create(code=code, defaults=defaults)
                except IntegrityError:
                    errors.append({"line": line_no, "error": f"'{name}' for grade {grade} already exists with another code"})
                    continue
                except DataError as exc:
                    errors.append({"line": line_no, "error": f"Invalid subject value: {exc}"})
                    continue
                stats["subjects_created" if created else "subjects_updated"] += 1
                seen_subjects[code] = subject

            # ---- Lesson (optional) ----
            title = row.get("lesson_title", "")
            if not title:
                continue
            if len(title) > 200:
                errors.append({"line": line_no, "error": "lesson_title exceeds 200 characters"})
                continue
            if subject.id not in next_order:
                last = subject.lessons.order_by("-order").values_list("order", flat=True).first() or 0
                next_order[subject.id] = last + 1
            try:
                order = int(row["lesson_order"]) if row.get("lesson_order") else next_order[subject.id]
                duration = int(row["duration_minutes"]) if row.get("duration_minutes") else 30
            except ValueError:
                errors.append({"line": line_no, "error": "lesson_order/duration_minutes must be numbers"})
                continue
            if order < 0 or duration < 0:
                errors.append({"line": line_no, "error": "lesson_order and duration_minutes cannot be negative"})
                continue
            lesson_status = valid_status.get((row.get("lesson_status") or "draft").lower())
            if not lesson_status:
                errors.append({"line": line_no, "error": "lesson_status must be Draft or Published"})
                continue
            try:
                with transaction.atomic():
                    _, created = Lesson.objects.update_or_create(
                        subject=subject,
                        title=title,
                        defaults={
                            "order": order,
                            "duration_minutes": duration,
                            "status": lesson_status,
                            "description": row.get("lesson_description", ""),
                            "objectives": row.get("objectives", ""),
                        },
                    )
            except (IntegrityError, DataError) as exc:
                errors.append({"line": line_no, "error": f"Could not save lesson '{title}': {exc}"})
                continue
            stats["lessons_created" if created else "lessons_updated"] += 1
            next_order[subject.id] = max(next_order[subject.id], order + 1)

        return Response({**stats, "errors": errors})

    @extend_schema(request={"multipart/form-data": LessonCSVImportSerializer})
    @action(detail=True, methods=["post"], url_path="import-lessons", parser_classes=[MultiPartParser, FormParser])
    def import_lessons(self, request, pk=None):
        """Bulk create/update lessons for this subject from a CSV file.

        Columns: title (required), order, duration_minutes, status (Draft/Published),
        description, objectives. Existing lessons with the same title are updated.
        """
        close_old_connections()
        subject = self.get_object()
        serializer = LessonCSVImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uploaded = serializer.validated_data["file"]

        if (uploaded.name or "").lower().endswith(".pdf"):
            try:
                result = import_subject_lessons_from_pdf(
                    subject,
                    uploaded,
                    lesson_status=serializer.validated_data.get("lesson_status") or "Published",
                    use_ai=serializer.validated_data.get("use_ai", False),
                    user=request.user,
                )
            except ValueError as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            return Response(result)

        try:
            text = uploaded.read().decode("utf-8-sig")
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
