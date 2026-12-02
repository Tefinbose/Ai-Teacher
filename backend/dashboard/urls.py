from django.urls import path

from .views import reports, summary

urlpatterns = [
    path("dashboard/summary/", summary, name="dashboard-summary"),
    path("reports/", reports, name="reports"),
]

