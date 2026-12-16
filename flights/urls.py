from django.urls import path

from .views import flights_by_date, today_flights, tomorrow_flights

urlpatterns = [
    path("today/", today_flights),
    path("tomorrow/", tomorrow_flights),
    path("by-date/", flights_by_date),
]
