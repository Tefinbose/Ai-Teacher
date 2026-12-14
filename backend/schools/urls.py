from rest_framework.routers import DefaultRouter

from .views import ClassRoomViewSet, StudentViewSet

router = DefaultRouter()
router.register("classes", ClassRoomViewSet, basename="classroom")
router.register("students", StudentViewSet, basename="student")

urlpatterns = router.urls
