from rest_framework.routers import DefaultRouter

from .views import AIModelViewSet, VoiceModelViewSet

router = DefaultRouter()
router.register("ai-models", AIModelViewSet, basename="ai-model")
router.register("voice-models", VoiceModelViewSet, basename="voice-model")

urlpatterns = router.urls

