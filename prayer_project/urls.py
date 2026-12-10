"""Root URL configuration for london_prayer_time_backend."""

from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    # Redirect root URL directly to interactive Swagger UI documentation
    path("", RedirectView.as_view(url="/swagger/", permanent=False)),
    path("admin/", admin.site.urls),
    # Application REST API & mobile HTML preview routes
    path("api/", include("prayers.urls")),
    # OpenAPI schema & Swagger UI endpoints
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("swagger/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
