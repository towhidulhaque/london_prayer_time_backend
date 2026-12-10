"""URL routing for the prayers REST API and mobile HTML preview."""

from django.urls import path
from . import views

urlpatterns = [
    path("health/", views.health_check, name="health-check"),
    path("prayers/", views.prayers_by_date, name="prayers-by-date"),
    path("ingest/", views.trigger_ingest, name="trigger-ingest"),
    path("mobile/", views.mobile_prayers_page, name="mobile-prayers"),
]
