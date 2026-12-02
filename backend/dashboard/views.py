from django.db.models import Avg, Count, Sum
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ai_services.models import AIModel, VoiceModel
from common.models import ServiceStatus, Status
from curriculum.models import Lesson, Subject
from knowledge.models import Document, QdrantCollection
from schools.models import ClassRoom, School, Student, Teacher


@extend_schema(responses=dict)
@api_view(["GET"])
def summary(request):
    """Numbers for the dashboard overview cards + system status tiles."""
    voice_online = VoiceModel.objects.filter(is_active=True, status=ServiceStatus.ONLINE).count()
    voice_total = VoiceModel.objects.filter(is_active=True).count()

    return Response(
        {
            "counts": {
                "students": Student.objects.count(),
                "active_students": Student.objects.filter(status=Status.ACTIVE).count(),
                "teachers": Teacher.objects.count(),
                "schools": School.objects.count(),
                "classes": ClassRoom.objects.count(),
                "subjects": Subject.objects.count(),
                "lessons": Lesson.objects.count(),
                "published_lessons": Lesson.objects.filter(status=Lesson.LessonStatus.PUBLISHED).count(),
                "documents": Document.objects.count(),
            },
            "ai_models": list(
                AIModel.objects.filter(is_active=True).values(
                    "id", "name", "status", "latency_ms", "requests_today", "last_checked"
                )
            ),
            "voice": {"online": voice_online, "total": voice_total},
            "qdrant": {
                "collections": QdrantCollection.objects.count(),
                "vectors": QdrantCollection.objects.aggregate(v=Sum("vectors"))["v"] or 0,
            },
            "recent_students": list(
                Student.objects.select_related("school", "classroom")
                .order_by("-created_at")[:5]
                .values("id", "name", "email", "school__name", "classroom__name", "progress", "status")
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
    """Basic aggregated reports."""
    return Response(
        {
            "students_by_school": list(
                School.objects.annotate(students_count=Count("students"), avg_progress=Avg("students__progress"))
                .values("id", "name", "students_count", "avg_progress")
                .order_by("-students_count")
            ),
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
            "ai_usage": list(AIModel.objects.values("name", "requests_today").order_by("-requests_today")),
            "classes": list(
                ClassRoom.objects.annotate(students_count=Count("students"))
                .values("id", "name", "grade", "school__name", "class_teacher__name", "students_count")
            ),
        }
    )
