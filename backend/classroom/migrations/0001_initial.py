import uuid
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [("schools", "0001_initial"), ("curriculum", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="StudentLearningProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("preferred_language", models.CharField(choices=[("en", "English"), ("ml", "Malayalam")], default="en", max_length=5)),
                ("strengths", models.JSONField(blank=True, default=list)),
                ("needs_review", models.JSONField(blank=True, default=list)),
                ("mastered_concepts", models.JSONField(blank=True, default=list)),
                ("learning_notes", models.TextField(blank=True)),
                ("student", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="learning_profile", to="schools.student")),
            ],
            options={"abstract": False},
        ),
        migrations.CreateModel(
            name="TeachingSession",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("public_id", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("language", models.CharField(choices=[("en", "English"), ("ml", "Malayalam")], default="en", max_length=5)),
                ("status", models.CharField(choices=[("Created", "Created"), ("Active", "Active"), ("Completed", "Completed"), ("Failed", "Failed")], default="Created", max_length=12)),
                ("tavus_conversation_id", models.CharField(blank=True, max_length=120)),
                ("conversation_url", models.URLField(blank=True)),
                ("transcript", models.JSONField(blank=True, default=list)),
                ("covered_concepts", models.JSONField(blank=True, default=list)),
                ("summary", models.TextField(blank=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("ended_at", models.DateTimeField(blank=True, null=True)),
                ("lesson", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="teaching_sessions", to="curriculum.lesson")),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="teaching_sessions", to="schools.student")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="teaching_sessions", to="curriculum.subject")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="ClassAssessment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("questions", models.JSONField(blank=True, default=list)),
                ("answers", models.JSONField(blank=True, default=list)),
                ("score", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("max_score", models.PositiveSmallIntegerField(default=0)),
                ("feedback", models.TextField(blank=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("session", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="assessment", to="classroom.teachingsession")),
            ],
            options={"abstract": False},
        ),
    ]
