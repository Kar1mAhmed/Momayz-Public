"""Root URL configuration. Each app owns its own routes."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("users/", include("users.urls")),
    path("otp/", include("otp.urls")),
    path("locations/", include("locations.urls")),
    path("flights/", include("flights.urls")),
    path("info/", include("flightsInfo.urls")),
    path("reservation/", include("reservations.urls")),
    path("payment/", include("payment.urls")),
    path("chat/", include("chat.urls")),
    path("settings/", include("settings.urls")),
]
