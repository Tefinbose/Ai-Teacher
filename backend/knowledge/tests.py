import io
import json
import shutil
import tempfile
from unittest.mock import patch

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


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class DocumentQwenQATests(APITestCase):
    def setUp(self):
        self.subject = Subject.objects.create(name="Science", code="SCI9", grade=9)

    def _upload_sample_doc(self) -> int:
        content = (
            "# Photosynthesis\n"
            "Photosynthesis takes place inside chloroplasts using chlorophyll.\n"
            "Plants convert carbon dioxide and water into glucose and oxygen using sunlight.\n\n"
            "# Cellular Respiration\n"
            "Mitochondria break down glucose to release ATP energy for the cell."
        ).encode()
        res = self.client.post(
            "/api/documents/",
            {
                "subject": self.subject.id,
                "module": "Module 1",
                "title": "Plant Energy Notes",
                "files": [SimpleUploadedFile("plant_energy.md", content)],
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, 201, res.data)
        return res.data[0]["id"]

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

    def test_qwen_document_analysis_endpoint(self):
        doc_id = self._upload_sample_doc()
        with patch("knowledge.qa.call_qwen_chat") as mock_qwen:
            mock_qwen.return_value = {
                "ok": True,
                "model": "qwen2.5-7b-instruct",
                "latency_ms": 210,
                "content": json.dumps(
                    {
                        "summary": "Covers photosynthesis in chloroplasts and ATP release via cellular respiration.",
                        "key_topics": ["Photosynthesis", "Chloroplasts", "Cellular Respiration"],
                        "suggested_questions": ["Where does photosynthesis take place?"],
                    }
                ),
            }
            res = self.client.post(f"/api/documents/{doc_id}/analyze/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn("chloroplasts", res.data["summary"])
        self.assertEqual(res.data["key_topics"], ["Photosynthesis", "Chloroplasts", "Cellular Respiration"])
        self.assertEqual(res.data["analyzed_by"], "qwen2.5-7b-instruct")

    def test_verified_answer_triggers_piper_tts(self):
        doc_id = self._upload_sample_doc()
        with (
            patch("knowledge.qa.call_qwen_chat") as mock_qwen,
            patch("knowledge.views.synthesize_piper_speech") as mock_piper,
        ):
            mock_qwen.return_value = {
                "ok": True,
                "model": "qwen2.5-7b-instruct",
                "latency_ms": 180,
                "content": json.dumps(
                    {
                        "response_type": "verified_answer",
                        "reply": "Photosynthesis takes place inside chloroplasts using chlorophyll.",
                        "citations": [1],
                        "evidence": "Photosynthesis takes place inside chloroplasts using chlorophyll.",
                    }
                ),
            }
            mock_piper.return_value = {
                "ok": True,
                "wav_bytes": b"RIFF....WAVE",
                "audio_base64": "UklGRi4AAABXQVZF",
                "mime_type": "audio/wav",
                "latency_ms": 95,
                "voice": "en_US-lessac-medium",
            }

            res = self.client.post(
                f"/api/documents/{doc_id}/ask/",
                {"question": "Where does photosynthesis take place?", "tts": True},
                format="json",
            )
            self.assertEqual(res.status_code, 200, res.data)
            self.assertTrue(res.data["verified"])
            self.assertEqual(res.data["response_type"], "verified_answer")
            self.assertEqual(res.data["citations"], [1])
            self.assertEqual(res.data["audio_base64"], "UklGRi4AAABXQVZF")
            self.assertEqual(res.data["tts_voice"], "en_US-lessac-medium")
            mock_piper.assert_called_once()

    def test_missing_information_asks_clarification_without_hallucinating(self):
        doc_id = self._upload_sample_doc()
        with (
            patch("knowledge.qa.call_qwen_chat") as mock_qwen,
            patch("knowledge.views.synthesize_piper_speech") as mock_piper,
        ):
            mock_qwen.return_value = {
                "ok": True,
                "model": "qwen2.5-7b-instruct",
                "latency_ms": 150,
                "content": json.dumps(
                    {
                        "response_type": "not_in_document",
                        "reply": (
                            "The boiling point of mercury is not covered in Plant Energy Notes. "
                            "Would you like to ask about Photosynthesis or Cellular Respiration instead?"
                        ),
                        "citations": [],
                        "evidence": "",
                    }
                ),
            }

            res = self.client.post(
                f"/api/documents/{doc_id}/ask/",
                {"question": "What is the boiling point of mercury?", "tts": True},
                format="json",
            )
            self.assertEqual(res.status_code, 200, res.data)
            self.assertFalse(res.data["verified"])
            self.assertEqual(res.data["response_type"], "not_in_document")
            self.assertNotIn("audio_base64", res.data)
            mock_piper.assert_not_called()

    def test_ungrounded_hallucination_is_blocked_by_verification_gate(self):
        doc_id = self._upload_sample_doc()
        with (
            patch("knowledge.qa.call_qwen_chat") as mock_qwen,
            patch("knowledge.views.synthesize_piper_speech") as mock_piper,
        ):
            mock_qwen.return_value = {
                "ok": True,
                "model": "qwen2.5-7b-instruct",
                "latency_ms": 140,
                "content": json.dumps(
                    {
                        "response_type": "verified_answer",
                        "reply": "Jupiter has ninety-five moons orbiting its magnetosphere.",
                        "citations": [1],
                        "evidence": "Jupiter magnetosphere orbital moons",
                    }
                ),
            }

            res = self.client.post(
                f"/api/documents/{doc_id}/ask/",
                {"question": "How many moons does Jupiter have?", "tts": True},
                format="json",
            )
            self.assertEqual(res.status_code, 200, res.data)
            self.assertFalse(res.data["verified"])
            self.assertEqual(res.data["response_type"], "not_in_document")
            mock_piper.assert_not_called()

    def test_unclear_question_requests_contextual_clarification_first(self):
        doc_id = self._upload_sample_doc()
        with patch("knowledge.qa.call_qwen_chat") as mock_qwen:
            res = self.client.post(
                f"/api/documents/{doc_id}/ask/",
                {"question": "explain it"},
                format="json",
            )
            self.assertEqual(res.status_code, 200, res.data)
            self.assertFalse(res.data["verified"])
            self.assertEqual(res.data["response_type"], "clarification")
            mock_qwen.assert_not_called()

