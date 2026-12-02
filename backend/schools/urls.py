from rest_framework.routers import DefaultRouter

from .views import ClassRoomViewSet, SchoolViewSet, StudentViewSet, TeacherViewSet

router = DefaultRouter()
router.register("schools", SchoolViewSet, basename="school")
router.register("classes", ClassRoomViewSet, basename="classroom")
router.register("teachers", TeacherViewSet, basename="teacher")
router.register("students", StudentViewSet, basename="student")

urlpatterns = router.urls

