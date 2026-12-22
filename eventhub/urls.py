from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    # EventHub API endpoints
    path("api/", include("events.urls")),
]
