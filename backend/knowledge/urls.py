from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import DocumentViewSet, QdrantCollectionViewSet, knowledge_status

router = DefaultRouter()
router.register("documents", DocumentViewSet, basename="document")
router.register("qdrant-collections", QdrantCollectionViewSet, basename="qdrant-collection")

urlpatterns = [
    path("knowledge/status/", knowledge_status, name="knowledge-status"),
    *router.urls,
]

