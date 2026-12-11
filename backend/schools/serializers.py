from rest_framework import serializers

from .models import ClassRoom, School, Student, Teacher


class SchoolSerializer(serializers.ModelSerializer):
    student_count = serializers.IntegerField(read_only=True)
    class_count = serializers.IntegerField(read_only=True)
    teacher_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = School
        fields = [
            "id", "name", "curriculum", "city", "principal", "email", "phone", "status",
            "student_count", "class_count", "teacher_count", "created_at", "updated_at",
        ]


class ClassRoomSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.name", read_only=True)
    class_teacher_name = serializers.CharField(source="class_teacher.name", read_only=True, default=None)
    student_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ClassRoom
        fields = [
            "id", "name", "school", "school_name", "grade", "class_teacher", "class_teacher_name",
            "student_count", "created_at", "updated_at",
        ]

    def validate(self, attrs):
        teacher = attrs.get("class_teacher", getattr(self.instance, "class_teacher", None))
        school = attrs.get("school", getattr(self.instance, "school", None))
        if teacher and school and teacher.school_id != school.id:
            raise serializers.ValidationError({"class_teacher": "Teacher must belong to the same school."})
        return attrs


class TeacherSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.name", read_only=True)
    subject_name = serializers.CharField(source="subject.name", read_only=True, default=None)
    class_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Teacher
        fields = [
            "id", "name", "email", "phone", "school", "school_name", "subject", "subject_name",
            "class_count", "status", "created_at", "updated_at",
        ]


class StudentSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.name", read_only=True)
    classroom_name = serializers.CharField(source="classroom.name", read_only=True, default=None)

    class Meta:
        model = Student
        fields = [
            "id", "name", "email", "school", "school_name", "classroom", "classroom_name",
            "grade", "progress", "status", "created_at", "updated_at",
        ]

    def validate(self, attrs):
        classroom = attrs.get("classroom", getattr(self.instance, "classroom", None))
        school = attrs.get("school", getattr(self.instance, "school", None))
        if classroom and school and classroom.school_id != school.id:
            raise serializers.ValidationError({"classroom": "Class must belong to the student's school."})
        return attrs

