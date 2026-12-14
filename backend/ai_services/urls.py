from django.urls import path

from .views import TeachingAskView

urlpatterns = [path("teaching/ask/", TeachingAskView.as_view(), name="teaching-ask")]
