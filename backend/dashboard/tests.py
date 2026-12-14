from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase

from knowledge.models import QdrantCollection
from schools.models import ClassRoom, School


class DashboardTests(APITestCase):
    def setUp(self):
        call_command("seed_demo", verbosity=0)

    def test_seed_is_idempotent_and_scert_b2c(self):
        call_command("seed_demo", verbosity=0)
        res = self.client.get("/api/dashboard/summary/")
        self.assertEqual(res.data["counts"]["students"], 1)
        self.assertEqual(res.data["counts"]["subjects"], 5)
        self.assertEqual(res.data["counts"]["lessons"], 6)
        self.assertEqual(School.objects.count(), 1)
        self.assertEqual(School.objects.first().curriculum, "SCERT")
        self.assertEqual(ClassRoom.objects.count(), 12)
        self.assertEqual(QdrantCollection.objects.count(), 0)

    def test_summary(self):
        res = self.client.get("/api/dashboard/summary/")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("ai_models", res.data)
        self.assertNotIn("voice", res.data)
        self.assertNotIn("schools", res.data["counts"])
        self.assertNotIn("teachers", res.data["counts"])
        self.assertEqual(len(res.data["recent_students"]), 1)

    def test_reports(self):
        res = self.client.get("/api/reports/")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("students_by_school", res.data)
        self.assertNotIn("ai_usage", res.data)
        self.assertEqual(len(res.data["lessons_by_subject"]), 5)


class AuthTests(APITestCase):
    def test_jwt_login(self):
        User.objects.create_user("admin", password="s3cret-pass!")
        res = self.client.post("/api/auth/token/", {"username": "admin", "password": "s3cret-pass!"})
        self.assertEqual(res.status_code, 200)
        self.assertIn("access", res.data)

    @override_settings(REQUIRE_AUTH=True)
    def test_require_auth_blocks_anonymous_but_allows_token(self):
        self.assertEqual(self.client.get("/api/students/").status_code, 401)

        User.objects.create_user("admin", password="s3cret-pass!")
        token = self.client.post("/api/auth/token/", {"username": "admin", "password": "s3cret-pass!"}).data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token['access']}")
        self.assertEqual(self.client.get("/api/students/").status_code, 200)
