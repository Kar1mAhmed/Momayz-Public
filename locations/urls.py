from django.urls import path

from .views import cities, governs

urlpatterns = [
    path("govern/", governs),
    path("city/", cities),
]
