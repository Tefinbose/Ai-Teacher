from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AIModelViewSet, TeachingAskView, VoiceModelViewSet

router = DefaultRouter()
router.register("ai-models", AIModelViewSet, basename="ai-model")
router.register("voice-models", VoiceModelViewSet, basename="voice-model")

urlpatterns = [path("teaching/ask/", TeachingAskView.as_view(), name="teaching-ask"), *router.urls]

