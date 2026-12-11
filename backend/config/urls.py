from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from classroom.tavus_llm import tavus_chat_completions

urlpatterns = [
    path("admin/", admin.site.urls),
    # Auth (JWT)
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    # API modules
    path("api/", include("schools.urls")),
    path("api/", include("curriculum.urls")),
    path("api/", include("knowledge.urls")),
    path("api/", include("ai_services.urls")),
    path("api/", include("classroom.urls")),
    path("api/tavus/v1/chat/completions", tavus_chat_completions, name="tavus-custom-llm"),
    path("api/", include("dashboard.urls")),
    # API docs
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

