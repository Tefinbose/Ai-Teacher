from django.contrib import admin

from .models import ClassRoom, School, Student, Teacher


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ["name", "curriculum", "city", "principal", "status"]
    list_filter = ["status", "curriculum", "city"]
    search_fields = ["name", "city", "principal"]


@admin.register(ClassRoom)
class ClassRoomAdmin(admin.ModelAdmin):
    list_display = ["name", "school", "grade", "class_teacher"]
    list_filter = ["school", "grade"]
    search_fields = ["name"]


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "school", "subject", "status"]
    list_filter = ["status", "school", "subject"]
    search_fields = ["name", "email"]


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "school", "classroom", "grade", "progress", "status"]
    list_filter = ["status", "school", "grade"]
    search_fields = ["name", "email"]

