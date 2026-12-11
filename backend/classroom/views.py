from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from curriculum.models import Lesson, Subject
from schools.models import Student
from .models import ClassAssessment, TeachingSession
from .serializers import (
    ClassAssessmentSerializer, FinishTeachingSessionSerializer,
    StartTeachingSessionSerializer, SubmitAssessmentSerializer, TeachingSessionSerializer,
)
from .services import (
    TavusConfigurationError, build_assessment, create_tavus_conversation,
    end_tavus_conversation, score_assessment, summarize_teaching_session,
)


class StartTeachingSessionView(APIView):
    def post(self, request):
        serializer = StartTeachingSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        student = get_object_or_404(Student, pk=data["student_id"], status="Active")
        subject = get_object_or_404(Subject, pk=data["subject_id"], grade=student.grade, status="Active")
        lesson = get_object_or_404(Lesson, pk=data["lesson_id"], subject=subject, status="Published")
        session = TeachingSession.objects.create(
            student=student, subject=subject, lesson=lesson, language=data["language"],
        )
        try:
            tavus_data = create_tavus_conversation(session)
        except TavusConfigurationError as exc:
            session.status = TeachingSession.Status.FAILED
            session.save(update_fields=["status", "updated_at"])
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as exc:
            session.status = TeachingSession.Status.FAILED
            session.save(update_fields=["status", "updated_at"])
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({
            "session": TeachingSessionSerializer(session).data,
            "tavus": tavus_data,
        }, status=status.HTTP_201_CREATED)


class FinishTeachingSessionView(APIView):
    def post(self, request, public_id):
        session = get_object_or_404(TeachingSession, public_id=public_id)
        serializer = FinishTeachingSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if session.status == TeachingSession.Status.ACTIVE:
            try:
                end_tavus_conversation(session)
            except Exception as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        session.transcript = data["transcript"]
        try:
            learning_summary = summarize_teaching_session(session, session.transcript)
        except Exception:
            learning_summary = {"summary": data["summary"], "covered_concepts": data["covered_concepts"], "strengths": [], "needs_review": []}
        session.covered_concepts = learning_summary.get("covered_concepts") or data["covered_concepts"]
        session.summary = learning_summary.get("summary") or data["summary"]
        session.status = TeachingSession.Status.COMPLETED
        session.ended_at = timezone.now()
        session.save()
        from .models import StudentLearningProfile
        profile, _ = StudentLearningProfile.objects.get_or_create(student=session.student)
        profile.strengths = list(dict.fromkeys(profile.strengths + learning_summary.get("strengths", [])))[-50:]
        profile.needs_review = list(dict.fromkeys(profile.needs_review + learning_summary.get("needs_review", [])))[-50:]
        profile.learning_notes = (profile.learning_notes + "\n" + session.summary).strip()[-8000:]
        profile.save(update_fields=["strengths", "needs_review", "learning_notes", "updated_at"])
        try:
            assessment = build_assessment(session)
        except Exception as exc:
            return Response({
                "session": TeachingSessionSerializer(session).data,
                "assessment": None,
                "assessment_status": "pending",
                "assessment_error": str(exc),
            }, status=status.HTTP_200_OK)
        return Response({
            "session": TeachingSessionSerializer(session).data,
            "assessment": ClassAssessmentSerializer(assessment).data,
            "assessment_status": "ready",
        })


class SubmitAssessmentView(APIView):
    def post(self, request, public_id):
        session = get_object_or_404(TeachingSession, public_id=public_id, status=TeachingSession.Status.COMPLETED)
        assessment = get_object_or_404(ClassAssessment, session=session)
        serializer = SubmitAssessmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = score_assessment(assessment, serializer.validated_data["answers"])
        return Response(ClassAssessmentSerializer(result).data)
