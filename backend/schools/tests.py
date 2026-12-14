from rest_framework.test import APITestCase

from .models import School, get_default_school


class StudentB2CAPITests(APITestCase):
    def test_student_auto_assigns_default_scert_school(self):
        res = self.client.post(
            "/api/students/",
            {"name": "Aarav Sharma", "email": "aarav@student.io", "grade": 8, "progress": 80},
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["school_name"], "State Board")
        school = School.objects.get(pk=res.data["school"])
        self.assertEqual(school.curriculum, School.Curriculum.SCERT)
        student_id = res.data["id"]

        res = self.client.patch(f"/api/students/{student_id}/", {"progress": 95})
        self.assertEqual(res.data["progress"], 95)

        res = self.client.get("/api/students/?search=aarav")
        self.assertEqual(res.data["count"], 1)

        res = self.client.delete(f"/api/students/{student_id}/")
        self.assertEqual(res.status_code, 204)

    def test_classroom_auto_assigns_default_school(self):
        res = self.client.post("/api/classes/", {"name": "Class 8", "grade": 8})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["school"], get_default_school().pk)

    def test_progress_must_be_0_to_100(self):
        res = self.client.post(
            "/api/students/",
            {"name": "X", "email": "x@s.io", "grade": 8, "progress": 150},
        )
        self.assertEqual(res.status_code, 400)

    def test_schools_and_teachers_routes_removed(self):
        self.assertEqual(self.client.get("/api/schools/").status_code, 404)
        self.assertEqual(self.client.get("/api/teachers/").status_code, 404)
