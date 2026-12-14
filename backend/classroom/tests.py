from types import SimpleNamespace
from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APITestCase

from common.http import HttpResult
from curriculum.models import Lesson, Subject
from schools.models import Student, get_default_school

from .models import ClassAssessment, StudentLearningProfile, TeachingSession
from .services import create_tavus_conversation


class ClassroomWorkflowTests(APITestCase):
    def setUp(self):
        self.school = get_default_school()
        self.student = Student.objects.create(
            name="Aarav Sharma", email="aarav@student.io", school=self.school, grade=8, status="Active"
        )
        self.subject = Subject.objects.create(name="Science", code="SCI8", grade=8, status="Active")
        self.lesson = Lesson.objects.create(
            subject=self.subject,
            title="Photosynthesis",
            description="How plants make food using sunlight.",
            objectives="Understand chlorophyll and sunlight.",
            status="Published",
        )

    @override_settings(TAVUS_API_KEY="tavus-key", TAVUS_PAL_ID="pal-123", DEFAULT_TEACHER_NAME="Maya")
    @patch("classroom.services.http_json")
    def test_create_tavus_conversation_includes_marker_greeting_and_memory(self, mock_http):
        prior = TeachingSession.objects.create(
            student=self.student,
            subject=self.subject,
            lesson=self.lesson,
            language="en",
            status=TeachingSession.Status.COMPLETED,
            summary="Covered chloroplasts.",
        )
        profile = StudentLearningProfile.objects.create(
            student=self.student,
            strengths=["Good curiosity"],
            needs_review=["Role of stomata"],
        )
        mock_http.return_value = HttpResult(
            True, 200, 50, {"conversation_id": "conv-1", "conversation_url": "https://tavus.daily.co/conv-1"}
        )

        session = TeachingSession.objects.create(
            student=self.student, subject=self.subject, lesson=self.lesson, language="en"
        )
        data = create_tavus_conversation(session)
        self.assertEqual(data["conversation_id"], "conv-1")

        payload = mock_http.call_args.kwargs["payload"]
        self.assertIn(f"SUPERNOVA_SESSION_ID: {session.public_id}", payload["conversational_context"])
        self.assertIn("You are Maya,", payload["conversational_context"])
        self.assertIn("Covered chloroplasts.", payload["conversational_context"])
        self.assertIn("Role of stomata", payload["conversational_context"])
        self.assertIn("Hello Aarav! I'm Maya", payload["custom_greeting"])
        self.assertEqual(profile.student_id, self.student.id)
        self.assertEqual(prior.status, "Completed")

    @override_settings(TAVUS_LLM_SHARED_SECRET="secret-xyz", GEMINI_API_KEY="gem-key", DEFAULT_TEACHER_NAME="Maya")
    @patch("classroom.tavus_llm._gemini_stream")
    @patch("classroom.tavus_llm.retrieve_curriculum_context")
    def test_tavus_custom_llm_resolves_session_and_streams_rag_reply(self, mock_retrieve, mock_stream):
        session = TeachingSession.objects.create(
            student=self.student, subject=self.subject, lesson=self.lesson, language="ml"
        )
        mock_retrieve.return_value = [
            {"document_title": "SCERT Science 8", "chunk_id": 4, "text": "Chlorophyll traps sunlight."}
        ]
        mock_stream.return_value = [SimpleNamespace(text="ക്ലോറോഫിൽ സൂര്യപ്രകാശം ആഗിരണം ചെയ്യുന്നു.")]

        # Unauthenticated fails
        unauth = self.client.post("/api/tavus/v1/chat/completions", {}, format="json")
        self.assertEqual(unauth.status_code, 401)

        res = self.client.post(
            "/api/tavus/v1/chat/completions",
            {
                "stream": False,
                "messages": [
                    {"role": "system", "content": f"Context...\nSUPERNOVA_SESSION_ID: {session.public_id}"},
                    {"role": "user", "content": "What does chlorophyll do?"},
                ],
            },
            format="json",
            HTTP_AUTHORIZATION="Bearer secret-xyz",
        )
        self.assertEqual(res.status_code, 200, res.content)
        body = res.json()
        self.assertIn("ക്ലോറോഫിൽ", body["choices"][0]["message"]["content"])
        prompt_sent = mock_stream.call_args.args[0]
        self.assertIn("Chlorophyll traps sunlight.", prompt_sent)
        self.assertIn("Speak in Malayalam.", prompt_sent)

    @patch("classroom.views.build_assessment")
    @patch("classroom.views.summarize_teaching_session")
    @patch("classroom.views.end_tavus_conversation")
    def test_finish_and_submit_assessment_updates_learning_profile(self, mock_end, mock_sum, mock_assess):
        session = TeachingSession.objects.create(
            student=self.student,
            subject=self.subject,
            lesson=self.lesson,
            language="en",
            status=TeachingSession.Status.ACTIVE,
            tavus_conversation_id="conv-2",
        )
        mock_sum.return_value = {
            "summary": "Student learned photosynthesis basics.",
            "covered_concepts": ["Chlorophyll"],
            "strengths": ["Asked thoughtful questions"],
            "needs_review": ["Light reaction"],
        }
        assessment = ClassAssessment.objects.create(
            session=session,
            max_score=2,
            questions=[
                {
                    "id": "q1",
                    "type": "mcq",
                    "question": "What traps sunlight?",
                    "options": ["Chlorophyll", "Root", "Stem", "Soil"],
                    "correct_option": 0,
                    "concept": "Chlorophyll",
                },
                {
                    "id": "q2",
                    "type": "mcq",
                    "question": "Gas released?",
                    "options": ["Nitrogen", "Oxygen", "Argon", "Neon"],
                    "correct_option": 1,
                    "concept": "Byproducts",
                },
            ],
        )
        mock_assess.return_value = assessment

        finish = self.client.post(
            f"/api/teaching/sessions/{session.public_id}/finish/",
            {"transcript": [{"role": "student", "content": "What is chlorophyll?"}]},
            format="json",
        )
        self.assertEqual(finish.status_code, 200)
        self.assertEqual(finish.data["session"]["status"], "Completed")
        self.assertEqual(finish.data["assessment_status"], "ready")
        self.assertNotIn("correct_option", finish.data["assessment"]["questions"][0])

        submit = self.client.post(
            f"/api/teaching/sessions/{session.public_id}/assessment/submit/",
            {"answers": [{"question_id": "q1", "selected_option": 0}, {"question_id": "q2", "selected_option": 0}]},
            format="json",
        )
        self.assertEqual(submit.status_code, 200)
        self.assertEqual(submit.data["score"], 1)
        profile = StudentLearningProfile.objects.get(student=self.student)
        self.assertIn("Chlorophyll", profile.mastered_concepts)
        self.assertIn("Byproducts", profile.needs_review)
