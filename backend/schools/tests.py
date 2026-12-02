from rest_framework.test import APITestCase

from .models import School


class SchoolStudentAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Greenwood High", city="Bengaluru")
        self.other = School.objects.create(name="Sunrise Academy", city="Chennai")

    def test_student_crud_and_search(self):
        res = self.client.post(
            "/api/students/",
            {"name": "Aarav Sharma", "email": "aarav@student.io", "school": self.school.id, "grade": 8, "progress": 80},
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["school_name"], "Greenwood High")
        student_id = res.data["id"]

        res = self.client.patch(f"/api/students/{student_id}/", {"progress": 95})
        self.assertEqual(res.data["progress"], 95)

        res = self.client.get("/api/students/?search=aarav")
        self.assertEqual(res.data["count"], 1)

        res = self.client.delete(f"/api/students/{student_id}/")
        self.assertEqual(res.status_code, 204)

    def test_progress_must_be_0_to_100(self):
        res = self.client.post(
            "/api/students/",
            {"name": "X", "email": "x@s.io", "school": self.school.id, "grade": 8, "progress": 150},
        )
        self.assertEqual(res.status_code, 400)

    def test_classroom_must_match_student_school(self):
        cls = self.client.post("/api/classes/", {"name": "8-A", "school": self.other.id, "grade": 8}).data
        res = self.client.post(
            "/api/students/",
            {"name": "Y", "email": "y@s.io", "school": self.school.id, "classroom": cls["id"], "grade": 8},
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("classroom", res.data)

    def test_school_list_has_counts(self):
        res = self.client.get("/api/schools/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("student_count", res.data["results"][0])

