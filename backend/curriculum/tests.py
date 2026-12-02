from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from .models import Lesson, Subject


class SubjectLessonAPITests(APITestCase):
    def setUp(self):
        self.subject = Subject.objects.create(name="Mathematics", code="MATH8", grade=8)

    def test_subject_gets_qdrant_collection(self):
        self.assertEqual(self.subject.qdrant_collection, "curriculum_mathematics")

    def test_create_lesson(self):
        res = self.client.post(
            "/api/lessons/", {"subject": self.subject.id, "title": "Linear Equations", "duration_minutes": 35}
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["subject_name"], "Mathematics")
        self.assertEqual(res.data["grade"], 8)

    def test_csv_import_creates_and_updates(self):
        csv_v1 = (
            "title,order,duration_minutes,status,description\n"
            "Linear Equations,1,35,Published,Solve for x\n"
            "Quadratic Equations,2,40,Draft,\n"
            ",3,20,Draft,missing title\n"
            "Bad Status,4,20,Maybe,\n"
        )
        res = self.client.post(
            f"/api/subjects/{self.subject.id}/import-lessons/",
            {"file": SimpleUploadedFile("lessons.csv", csv_v1.encode(), content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["created"], 2)
        self.assertEqual(len(res.data["errors"]), 2)

        csv_v2 = "title,duration_minutes,status\nLinear Equations,50,Published\n"
        res = self.client.post(
            f"/api/subjects/{self.subject.id}/import-lessons/",
            {"file": SimpleUploadedFile("lessons.csv", csv_v2.encode(), content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.data["updated"], 1)
        self.assertEqual(Lesson.objects.get(title="Linear Equations").duration_minutes, 50)

    def test_csv_without_title_column_rejected(self):
        res = self.client.post(
            f"/api/subjects/{self.subject.id}/import-lessons/",
            {"file": SimpleUploadedFile("x.csv", b"name\nfoo\n", content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 400)

