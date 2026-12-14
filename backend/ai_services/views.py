from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import TeachingAskSerializer
from .teaching import generate_teaching_response


class TeachingAskView(APIView):
    """Student-facing teaching endpoint backed by Gemini and Qdrant RAG."""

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
