from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.views import APIView
from rest_framework.response import Response

from .models import AIModel, VoiceModel
from .piper_tts import synthesize_piper_speech
from .serializers import (
    AIModelSerializer, PiperSpeakSerializer, TeachingAskSerializer, TestPromptSerializer, VoiceModelSerializer,
)
from .services import check_ai_model, check_voice_model, test_prompt
from .teaching import generate_teaching_response


class AIModelViewSet(viewsets.ModelViewSet):
    """LLMs used by the AI Teacher (Mistral, Qwen...)."""

    queryset = AIModel.objects.all()
    serializer_class = AIModelSerializer
    filterset_fields = ["status", "is_active"]
    search_fields = ["name", "model_id", "role"]

    @action(detail=True, methods=["post"])
    def check(self, request, pk=None):
        """Ping the model server and update its status/latency."""
        return Response(self.get_serializer(check_ai_model(self.get_object())).data)

    @action(detail=False, methods=["post"], url_path="check-all")
    def check_all(self, request):
        models = [check_ai_model(m) for m in AIModel.objects.filter(is_active=True)]
        return Response(self.get_serializer(models, many=True).data)

    @extend_schema(request=TestPromptSerializer, responses=dict)
    @action(detail=True, methods=["post"])
    def test(self, request, pk=None):
        """Send a test prompt to the model and return its reply."""
        serializer = TestPromptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = test_prompt(self.get_object(), **serializer.validated_data)
        return Response(result, status=status.HTTP_200_OK if result["ok"] else status.HTTP_502_BAD_GATEWAY)


class VoiceModelViewSet(viewsets.ModelViewSet):
    queryset = VoiceModel.objects.all()
    serializer_class = VoiceModelSerializer
    filterset_fields = ["type", "status", "is_active"]
    search_fields = ["name", "languages"]

    @action(detail=True, methods=["post"])
    def check(self, request, pk=None):
        return Response(self.get_serializer(check_voice_model(self.get_object())).data)

    @action(detail=False, methods=["post"], url_path="check-all")
    def check_all(self, request):
        models = [check_voice_model(m) for m in VoiceModel.objects.filter(is_active=True)]
        return Response(self.get_serializer(models, many=True).data)

    @extend_schema(request=PiperSpeakSerializer, responses=dict)
    @action(detail=False, methods=["post"], url_path="piper/speak")
    def piper_speak(self, request):
        """Synthesize natural-sounding speech with Piper TTS and return base64 WAV audio."""
        serializer = PiperSpeakSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        res = synthesize_piper_speech(
            serializer.validated_data["text"],
            voice_name=serializer.validated_data.get("voice"),
        )
        if not res["ok"]:
            return Response({"ok": False, "error": res["error"]}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(
            {
                "ok": True,
                "audio_base64": res["audio_base64"],
                "mime_type": res["mime_type"],
                "latency_ms": res["latency_ms"],
                "voice": res["voice"],
            }
        )



class TeachingAskView(APIView):
    """First student-facing teaching endpoint, backed by Gemini."""

    @extend_schema(request=TeachingAskSerializer, responses=dict)
    def post(self, request):
        serializer = TeachingAskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = generate_teaching_response(**serializer.validated_data)
        if not result["ok"]:
            response_status = (
                status.HTTP_503_SERVICE_UNAVAILABLE
                if result.get("status") == "not_configured"
                else status.HTTP_502_BAD_GATEWAY
            )
            return Response(result, status=response_status)
        return Response(result, status=status.HTTP_200_OK)
