from django.db.models import Count
from rest_framework import viewsets

from .models import ClassRoom, Student
from .serializers import ClassRoomSerializer, StudentSerializer


class ClassRoomViewSet(viewsets.ModelViewSet):
    serializer_class = ClassRoomSerializer
    filterset_fields = ["grade"]
    search_fields = ["name"]
    ordering_fields = ["grade", "name"]

    def get_queryset(self):
        return ClassRoom.objects.select_related("school").annotate(
            student_count=Count("students")
        ).order_by("grade", "name")


class StudentViewSet(viewsets.ModelViewSet):
    serializer_class = StudentSerializer
    filterset_fields = ["classroom", "grade", "status"]
    search_fields = ["name", "email", "classroom__name"]
    ordering_fields = ["name", "grade", "progress", "created_at"]

    def get_queryset(self):
        return Student.objects.select_related("school", "classroom")
