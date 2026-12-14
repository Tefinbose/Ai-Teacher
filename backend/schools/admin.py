from django.contrib import admin

from .models import ClassRoom, Student


@admin.register(ClassRoom)
class ClassRoomAdmin(admin.ModelAdmin):
    list_display = ["name", "grade"]
    list_filter = ["grade"]
    search_fields = ["name"]


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "grade", "classroom", "progress", "status"]
    list_filter = ["status", "grade"]
    search_fields = ["name", "email"]
