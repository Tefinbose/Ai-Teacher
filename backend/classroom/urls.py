from django.urls import path
from .views import FinishTeachingSessionView, StartTeachingSessionView, SubmitAssessmentView

urlpatterns = [
    path("teaching/sessions/", StartTeachingSessionView.as_view(), name="teaching-session-start"),
    path("teaching/sessions/<uuid:public_id>/finish/", FinishTeachingSessionView.as_view(), name="teaching-session-finish"),
    path("teaching/sessions/<uuid:public_id>/assessment/submit/", SubmitAssessmentView.as_view(), name="teaching-assessment-submit"),
]
