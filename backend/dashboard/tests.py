from django.core.management import call_command
from django.test import override_settings
from django.contrib.auth.models import User
from rest_framework.test import APITestCase


class DashboardTests(APITestCase):
    def setUp(self):
        call_command("seed_demo", verbosity=0)

    def test_seed_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        res = self.client.get("/api/dashboard/summary/")
        self.assertEqual(res.data["counts"]["students"], 8)
        self.assertEqual(res.data["counts"]["schools"], 4)

    def test_summary(self):
        res = self.client.get("/api/dashboard/summary/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["ai_models"]), 2)
        self.assertEqual(res.data["voice"], {"online": 2, "total": 3})
        self.assertEqual(len(res.data["recent_students"]), 5)

    def test_reports(self):
        res = self.client.get("/api/reports/")
        self.assertEqual(res.status_code, 200)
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
