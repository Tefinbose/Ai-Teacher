"""Load demo data matching the Next.js mock data.

    python manage.py seed_demo           # add/update demo rows
    python manage.py seed_demo --flush   # wipe app data first
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from ai_services.models import AIModel, VoiceModel
from curriculum.models import Lesson, Subject
from knowledge.models import Document, QdrantCollection
from schools.models import ClassRoom, School, Student, Teacher

SCHOOLS = [
    ("Greenwood High", "Bengaluru", "Dr. Anil Kumar", "Active"),
    ("Sunrise Academy", "Chennai", "Mrs. Lakshmi R.", "Active"),
    ("Lakeview School", "Hyderabad", "Mr. Farhan Ali", "Active"),
    ("Riverside Public", "Kochi", "Ms. Teresa Joseph", "Inactive"),
]

SUBJECTS = [
    ("Mathematics", "MATH8", 8),
    ("Science", "SCI8", 8),
    ("English", "ENG9", 9),
    ("History", "HIS7", 7),
    ("Computer Science", "CS10", 10),
]

LESSONS = [
    ("MATH8", "Linear Equations", 35, "Published"),
    ("MATH8", "Quadratic Equations", 40, "Draft"),
    ("SCI8", "Photosynthesis", 30, "Published"),
    ("ENG9", "Essay Writing Basics", 40, "Draft"),
    ("HIS7", "The Mughal Empire", 25, "Published"),
    ("CS10", "Intro to Python", 45, "Published"),
]

TEACHERS = [
    ("Priya Verma", "priya@school.io", "Greenwood High", "MATH8", "Active"),
    ("Arjun Reddy", "arjun@school.io", "Sunrise Academy", "SCI8", "Active"),
    ("Sneha Kapoor", "sneha@school.io", "Lakeview School", "ENG9", "Active"),
    ("Rahul Das", "rahul@school.io", "Riverside Public", "HIS7", "Inactive"),
    ("Kavya Menon", "kavya@school.io", "Greenwood High", "CS10", "Active"),
]

CLASSES = [
    ("8-A", "Greenwood High", 8, "priya@school.io"),
    ("8-B", "Sunrise Academy", 8, "arjun@school.io"),
    ("9-B", "Sunrise Academy", 9, None),
    ("7-A", "Lakeview School", 7, "sneha@school.io"),
    ("9-A", "Lakeview School", 9, None),
    ("10-C", "Greenwood High", 10, "kavya@school.io"),
    ("6-A", "Riverside Public", 6, "rahul@school.io"),
    ("7-B", "Riverside Public", 7, None),
]

STUDENTS = [
    ("Aarav Sharma", "aarav@student.io", "Greenwood High", "8-A", 8, 82, "Active"),
    ("Diya Patel", "diya@student.io", "Sunrise Academy", "9-B", 9, 91, "Active"),
    ("Kabir Singh", "kabir@student.io", "Lakeview School", "7-A", 7, 64, "Active"),
    ("Ananya Iyer", "ananya@student.io", "Greenwood High", "10-C", 10, 77, "Inactive"),
    ("Rohan Mehta", "rohan@student.io", "Riverside Public", "6-A", 6, 55, "Active"),
    ("Ishita Rao", "ishita@student.io", "Sunrise Academy", "8-B", 8, 88, "Active"),
    ("Vivaan Gupta", "vivaan@student.io", "Lakeview School", "9-A", 9, 72, "Active"),
    ("Meera Nair", "meera@student.io", "Riverside Public", "7-B", 7, 46, "Inactive"),
]

AI_MODELS = [
    dict(name="Mistral", slug="mistral", model_id="redule26/ministral-8b:latest", version="Ministral 8B (Ollama)",
         role="Primary tutor / explanations", endpoint="http://localhost:11434/v1", context_window="32K",
         status="Online", latency_ms=420, requests_today=12840, uptime=99.9, gpu_usage=68),
    dict(name="Qwen", slug="qwen", model_id="qwen2.5:3b", version="Qwen2.5 3B Instruct (Ollama)",
         role="Document analysis, grounded Q&A & multilingual", endpoint="http://localhost:11434/v1", context_window="32K",
         status="Online", latency_ms=350, requests_today=6420, uptime=99.5, gpu_usage=54),
]

VOICE_MODELS = [
    dict(name="Whisper Large v3", slug="whisper", type="Speech-to-Text", languages="EN, HI, TA, TE",
         endpoint="http://localhost:8010/health", status="Online", latency_ms=650, usage_today=3210),
    dict(name="Piper TTS", slug="piper", type="Text-to-Speech", languages="EN, HI",
         endpoint="http://localhost:8011/health", status="Online", latency_ms=180, usage_today=4105),
    dict(name="XTTS v2", slug="xtts", type="Text-to-Speech", languages="EN, HI, TA",
         endpoint="http://localhost:8012/health", status="Offline", latency_ms=0, usage_today=0),
]

COLLECTIONS = [
    ("curriculum_mathematics", 48210, 1024, 6, "Green"),
    ("curriculum_science", 39875, 1024, 5, "Green"),
    ("curriculum_english", 21430, 1024, 3, "Yellow"),
    ("teacher_notes", 8120, 1024, 2, "Green"),
]


class Command(BaseCommand):
    help = "Load demo data for the AI Teacher admin panel."

    def add_arguments(self, parser):
        parser.add_argument("--flush", action="store_true", help="Delete existing app data first")

    @transaction.atomic
    def handle(self, *args, flush=False, **options):
        if flush:
            for model in (Document, Lesson, Student, ClassRoom, Teacher, Subject, School,
                          AIModel, VoiceModel, QdrantCollection):
                model.objects.all().delete()
            self.stdout.write("Flushed existing data.")

        schools = {}
        for name, city, principal, status in SCHOOLS:
            schools[name], _ = School.objects.update_or_create(
                name=name, defaults={"city": city, "principal": principal, "status": status}
            )

        subjects = {}
        for name, code, grade in SUBJECTS:
            subjects[code], _ = Subject.objects.update_or_create(
                code=code, defaults={"name": name, "grade": grade}
            )

        for i, (code, title, duration, status) in enumerate(LESSONS, start=1):
            Lesson.objects.update_or_create(
                subject=subjects[code], title=title,
                defaults={"order": i, "duration_minutes": duration, "status": status},
            )

        teachers = {}
        for name, email, school, code, status in TEACHERS:
            teachers[email], _ = Teacher.objects.update_or_create(
                email=email,
                defaults={"name": name, "school": schools[school], "subject": subjects[code], "status": status},
            )

        classes = {}
        for name, school, grade, teacher_email in CLASSES:
            classes[(school, name)], _ = ClassRoom.objects.update_or_create(
                school=schools[school], name=name,
                defaults={"grade": grade, "class_teacher": teachers.get(teacher_email)},
            )

        for name, email, school, class_name, grade, progress, status in STUDENTS:
            Student.objects.update_or_create(
                email=email,
                defaults={
                    "name": name, "school": schools[school], "classroom": classes[(school, class_name)],
                    "grade": grade, "progress": progress, "status": status,
                },
            )

        for data in AI_MODELS:
            AIModel.objects.update_or_create(slug=data["slug"], defaults=data)
        for data in VOICE_MODELS:
            VoiceModel.objects.update_or_create(slug=data["slug"], defaults=data)
        for name, vectors, dim, segments, status in COLLECTIONS:
            QdrantCollection.objects.update_or_create(
                name=name, defaults={"vectors": vectors, "dimension": dim, "segments": segments, "status": status}
            )

        self.stdout.write(self.style.SUCCESS("Demo data loaded."))

