import io
import shutil
import tempfile
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from curriculum.models import Lesson, Subject

from .models import Document
from .services import chunk_text, retrieve_curriculum_context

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
        self.assertEqual(res.data[0]["curriculum"], "SCERT")

    def test_pptx_upload_extracts_slide_text(self):
        from pptx import Presentation

        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[0])
        slide.shapes.title.text = "Newton's Laws of Motion"
        slide.placeholders[1].text = "Force equals mass times acceleration."
        buf = io.BytesIO()
        prs.save(buf)

        res = self.client.post(
            "/api/documents/",
            {
                "subject": self.subject.id,
                "files": [SimpleUploadedFile("newton.pptx", buf.getvalue())],
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data[0]["status"], "Ready")
        self.assertGreaterEqual(res.data[0]["chunk_count"], 1)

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

    def test_legacy_qwen_analyze_and_ask_endpoints_removed(self):
        res = self.client.post("/api/documents/1/analyze/")
        self.assertEqual(res.status_code, 404)
        res = self.client.post("/api/documents/1/ask/", {"question": "hi"}, format="json")
        self.assertEqual(res.status_code, 404)

    @patch("knowledge.services.http_json")
    @patch("knowledge.services._gemini_embed")
    def test_gemini_embed_and_qdrant_indexing_sets_indexed_status(self, mock_embed, mock_http):
        from common.http import HttpResult

        mock_embed.return_value = [[0.1] * 768]
        # 1) _ensure_qdrant_collection GET -> ok with 768 dim; 2) delete_document_vectors POST -> ok; 3) upsert PUT -> ok
        mock_http.side_effect = [
            HttpResult(True, 200, 10, {"result": {"config": {"params": {"vectors": {"size": 768}}}}}),
            HttpResult(True, 200, 10, {"status": "ok"}),
            HttpResult(True, 200, 10, {"status": "ok"}),
        ]
        res = self.client.post(
            f"/api/lessons/{self.lesson.id}/upload/",
            {"files": [SimpleUploadedFile("scert.txt", b"Chlorophyll absorbs sunlight for photosynthesis.")]},
            format="multipart",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data[0]["status"], "Indexed")
        self.assertEqual(res.data[0]["chunk_count"], 1)
        upsert_payload = mock_http.call_args_list[2].kwargs["payload"]
        point_payload = upsert_payload["points"][0]["payload"]
        self.assertIsNone(point_payload["school_id"])
        self.assertEqual(point_payload["curriculum"], "SCERT")
        self.assertEqual(point_payload["grade"], 8)
        self.assertEqual(point_payload["subject_id"], self.subject.id)
        self.assertEqual(point_payload["lesson_id"], self.lesson.id)

    @patch("knowledge.services.http_json")
    @patch("knowledge.services._gemini_embed")
    def test_retrieve_curriculum_context_queries_qdrant_with_scert_filter(self, mock_embed, mock_http):
        from common.http import HttpResult

        mock_embed.return_value = [[0.2] * 768]
        mock_http.return_value = HttpResult(
            True, 200, 12, {"result": [{"score": 0.91, "payload": {"text": "Plants make glucose.", "chunk_id": 1}}]}
        )
        items = retrieve_curriculum_context(subject=self.subject, lesson=self.lesson, question="What is photosynthesis?")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["text"], "Plants make glucose.")
        search_payload = mock_http.call_args.kwargs["payload"]
        must = search_payload["filter"]["must"]
        self.assertIn({"key": "curriculum", "match": {"value": "SCERT"}}, must)
        self.assertIn({"is_empty": {"key": "school_id"}}, must)


class ChunkTextTests(APITestCase):
    def test_chunks_respect_size_and_cover_text(self):
        text = " ".join(f"Sentence number {i}." for i in range(500))
        chunks = chunk_text(text, size=300, overlap=50)
        self.assertTrue(all(len(c) <= 300 for c in chunks))
        self.assertIn("Sentence number 0.", chunks[0])
        self.assertIn("Sentence number 499.", chunks[-1])

    def test_short_text_single_chunk(self):
        self.assertEqual(chunk_text("Hello world."), ["Hello world."])
