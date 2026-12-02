from django.db.models import Count
from rest_framework import viewsets

from .models import ClassRoom, School, Student, Teacher
from .serializers import ClassRoomSerializer, SchoolSerializer, StudentSerializer, TeacherSerializer


class SchoolViewSet(viewsets.ModelViewSet):
    """CRUD for schools. Search: ?search=  Filter: ?status=&city="""

    serializer_class = SchoolSerializer
    filterset_fields = ["status", "city"]
    search_fields = ["name", "city", "principal"]
    ordering_fields = ["name", "city", "created_at"]

    def get_queryset(self):
        return School.objects.annotate(
            student_count=Count("students", distinct=True),
            class_count=Count("classes", distinct=True),
            teacher_count=Count("teachers", distinct=True),
        ).order_by("name")


class ClassRoomViewSet(viewsets.ModelViewSet):
    serializer_class = ClassRoomSerializer
    filterset_fields = ["school", "grade", "class_teacher"]
    search_fields = ["name", "school__name", "class_teacher__name"]
    ordering_fields = ["name", "grade"]

    def get_queryset(self):
        return ClassRoom.objects.select_related("school", "class_teacher").annotate(
            student_count=Count("students")
        ).order_by("school__name", "grade", "name")


class TeacherViewSet(viewsets.ModelViewSet):
    serializer_class = TeacherSerializer
    filterset_fields = ["school", "subject", "status"]
    search_fields = ["name", "email", "school__name", "subject__name"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        return (
            Teacher.objects.select_related("school", "subject")
            .annotate(class_count=Count("classes"))
            .order_by("name")
        )


class StudentViewSet(viewsets.ModelViewSet):
    serializer_class = StudentSerializer
    filterset_fields = ["school", "classroom", "grade", "status"]
    search_fields = ["name", "email", "school__name", "classroom__name"]
    ordering_fields = ["name", "grade", "progress", "created_at"]

    def get_queryset(self):
        return Student.objects.select_related("school", "classroom")
