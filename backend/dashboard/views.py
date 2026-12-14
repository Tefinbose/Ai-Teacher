from django.db.models import Avg, Count, Sum
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view
from rest_framework.response import Response

from common.models import Status
from curriculum.models import Lesson, Subject
from knowledge.models import Document, QdrantCollection
from schools.models import Student


@extend_schema(responses=dict)
@api_view(["GET"])
def summary(request):
    """Overview cards + SCERT knowledge-base status for the B2C admin panel."""
    return Response(
        {
            "counts": {
                "students": Student.objects.count(),
                "active_students": Student.objects.filter(status=Status.ACTIVE).count(),
                "subjects": Subject.objects.count(),
                "lessons": Lesson.objects.count(),
                "published_lessons": Lesson.objects.filter(status=Lesson.LessonStatus.PUBLISHED).count(),
                "documents": Document.objects.count(),
                "indexed_documents": Document.objects.filter(status=Document.ProcessingStatus.INDEXED).count(),
            },
            "qdrant": {
                "collections": QdrantCollection.objects.count(),
                "vectors": QdrantCollection.objects.aggregate(v=Sum("vectors"))["v"] or 0,
            },
            "recent_students": list(
                Student.objects.order_by("-created_at")[:5].values(
                    "id", "name", "email", "grade", "progress", "status"
                )
            ),
            "recent_documents": list(
                Document.objects.order_by("-created_at")[:5].values(
                    "id", "title", "subject__name", "status", "created_at"
                )
            ),
        }
    )


@extend_schema(responses=dict)
@api_view(["GET"])
def reports(request):
    """Aggregated SCERT curriculum, document indexing, and student progress reports."""
    return Response(
        {
            "progress_by_grade": list(
                Student.objects.values("grade")
                .annotate(students=Count("id"), avg_progress=Avg("progress"))
                .order_by("grade")
            ),
            "lessons_by_subject": list(
                Subject.objects.annotate(
                    lesson_count=Count("lessons", distinct=True),
                    document_count=Count("documents", distinct=True),
                )
                .values("id", "name", "grade", "lesson_count", "document_count")
                .order_by("grade", "name")
            ),
            "documents_by_status": list(
                Document.objects.values("status").annotate(count=Count("id")).order_by("status")
            ),
        }
    )
