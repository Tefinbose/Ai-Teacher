import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from curriculum.models import Lesson, Subject

from .models import Document
from .services import chunk_text

TEMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class LessonUploadTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.subject = Subject.objects.create(name="Science", code="SCI8", grade=8)
        self.lesson = Lesson.objects.create(subject=self.subject, title="Photosynthesis")

    def test_upload_text_file_to_lesson_is_chunked(self):
        text = ("Plants make food using sunlight. " * 100).encode()
        res = self.client.post(
            f"/api/lessons/{self.lesson.id}/upload/",
            {"files": [SimpleUploadedFile("photosynthesis_notes.txt", text)]},
            format="multipart",
        )
        self.assertEqual(res.status_code, 201, res.data)
        doc = res.data[0]
        self.assertEqual(doc["status"], "Ready")
        self.assertEqual(doc["file_type"], "text")
        self.assertEqual(doc["collection"], "curriculum_science")
        self.assertEqual(doc["lesson"], self.lesson.id)
        self.assertGreater(doc["chunk_count"], 1)

        # Lesson detail lists its materials
        detail = self.client.get(f"/api/lessons/{self.lesson.id}/").data
        self.assertEqual(len(detail["materials"]), 1)

        # Chunk preview
        chunks = self.client.get(f"/api/documents/{doc['id']}/chunks/").data
        self.assertEqual(chunks["count"], doc["chunk_count"])

    def test_upload_multiple_via_documents_endpoint(self):
        res = self.client.post(
            "/api/documents/",
            {
                "subject": self.subject.id,
                "files": [
                    SimpleUploadedFile("a.md", b"# Cells\nCells are the basic unit of life."),
                    SimpleUploadedFile("lecture.mp4", b"\x00\x00fake-video"),
                ],
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, 201, res.data)
        statuses = {d["file_type"]: d["status"] for d in res.data}
        self.assertEqual(statuses, {"text": "Ready", "video": "Stored"})

    def test_rejects_unsupported_file_type(self):
        res = self.client.post(
            f"/api/lessons/{self.lesson.id}/upload/",
            {"files": [SimpleUploadedFile("virus.exe", b"MZ")]},
            format="multipart",
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    def test_empty_text_file_fails_gracefully(self):
        res = self.client.post(
            f"/api/lessons/{self.lesson.id}/upload/",
            {"files": [SimpleUploadedFile("empty.txt", b"   ")]},
            format="multipart",
        )
        self.assertEqual(res.data[0]["status"], "Failed")
        self.assertIn("No text", res.data[0]["error"])

    def test_upload_stores_module_name(self):
        res = self.client.post(
            "/api/documents/",
            {
                "subject": self.subject.id,
                "module": "Module 1",
                "title": "Class notes",
                "files": [SimpleUploadedFile("notes.txt", b"The Mughal Empire began in 1526.")],
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data[0]["module_name"], "Module 1")
        self.assertEqual(res.data[0]["title"], "Class notes")
        listed = self.client.get(f"/api/documents/?subject={self.subject.id}&module_name=Module 1").data
        self.assertEqual(listed["count"], 1)

    def test_lesson_must_belong_to_subject(self):
        other = Subject.objects.create(name="Maths", code="M8", grade=8)
        res = self.client.post(
            "/api/documents/",
            {"subject": other.id, "lesson": self.lesson.id, "files": [SimpleUploadedFile("a.txt", b"hello")]},
            format="multipart",
        )
        self.assertEqual(res.status_code, 404)


class ChunkTextTests(APITestCase):
    def test_chunks_respect_size_and_cover_text(self):
        text = " ".join(f"Sentence number {i}." for i in range(500))
        chunks = chunk_text(text, size=300, overlap=50)
        self.assertTrue(all(len(c) <= 300 for c in chunks))
        self.assertIn("Sentence number 0.", chunks[0])
        self.assertIn("Sentence number 499.", chunks[-1])

    def test_short_text_single_chunk(self):
        self.assertEqual(chunk_text("Hello world."), ["Hello world."])

