"""Load SCERT B2C demo data (Classes 1-12, sample subjects/chapters, demo student).

    python manage.py seed_demo           # add/update SCERT demo rows
    python manage.py seed_demo --flush   # wipe app data first
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from curriculum.models import Lesson, Subject
from knowledge.models import Document, QdrantCollection
from schools.models import ClassRoom, Student, get_default_school

SUBJECTS = [
    ("Mathematics", "MATH8", 8),
    ("Science", "SCI8", 8),
    ("English", "ENG9", 9),
    ("Social Science", "HIS7", 7),
    ("Information & Communications Technology", "CS10", 10),
]

LESSONS = [
    ("MATH8", "Linear Equations", 35, "Published"),
    ("MATH8", "Quadratic Equations", 40, "Draft"),
    ("SCI8", "Photosynthesis", 30, "Published"),
    ("ENG9", "Essay Writing Basics", 40, "Published"),
    ("HIS7", "Medieval India", 25, "Published"),
    ("CS10", "Intro to Python", 45, "Published"),
]


class Command(BaseCommand):
    help = "Load SCERT B2C demo data for Classes 1-12."

    def add_arguments(self, parser):
        parser.add_argument("--flush", action="store_true", help="Delete existing app data first")

    @transaction.atomic
    def handle(self, *args, flush=False, **options):
        if flush:
            for model in (Document, Lesson, Student, ClassRoom, Subject, QdrantCollection):
                model.objects.all().delete()
            self.stdout.write("Flushed existing data.")

        default_school = get_default_school()

        classes = {}
        for grade in range(1, 13):
            classes[grade], _ = ClassRoom.objects.update_or_create(
                school=default_school,
                name=f"Class {grade}",
                defaults={"grade": grade, "class_teacher": None},
            )

        subjects = {}
        for name, code, grade in SUBJECTS:
            subjects[code], _ = Subject.objects.update_or_create(
                code=code, defaults={"name": name, "grade": grade}
            )

        for i, (code, title, duration, status) in enumerate(LESSONS, start=1):
            Lesson.objects.update_or_create(
                subject=subjects[code],
                title=title,
                defaults={"order": i, "duration_minutes": duration, "status": status},
            )

        Student.objects.update_or_create(
            email="aarav@student.io",
            defaults={
                "name": "Aarav Sharma",
                "school": default_school,
                "classroom": classes[8],
                "grade": 8,
                "progress": 65,
                "status": "Active",
            },
        )

        self.stdout.write(self.style.SUCCESS("SCERT B2C demo data loaded."))
