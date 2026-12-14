from rest_framework import serializers

from .models import ClassRoom, School, Student, get_default_school


class ClassRoomSerializer(serializers.ModelSerializer):
    school = serializers.PrimaryKeyRelatedField(queryset=School.objects.all(), required=False, allow_null=True)
    school_name = serializers.CharField(source="school.name", read_only=True)
    student_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ClassRoom
        fields = [
            "id", "name", "school", "school_name", "grade", "student_count", "created_at", "updated_at",
        ]
        validators = []

    def validate(self, attrs):
        school = attrs.get("school", getattr(self.instance, "school", None)) or get_default_school()
        name = attrs.get("name", getattr(self.instance, "name", None))
        if name:
            qs = ClassRoom.objects.filter(school=school, name=name)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({"name": "A class with this name already exists."})
        return attrs

    def create(self, validated_data):
        if not validated_data.get("school"):
            validated_data["school"] = get_default_school()
        return super().create(validated_data)


class StudentSerializer(serializers.ModelSerializer):
    school = serializers.PrimaryKeyRelatedField(queryset=School.objects.all(), required=False, allow_null=True)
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

    def create(self, validated_data):
        if not validated_data.get("school"):
            validated_data["school"] = get_default_school()
        return super().create(validated_data)
