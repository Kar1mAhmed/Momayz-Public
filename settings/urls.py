from django.urls import path

from .views import faq

urlpatterns = [
    path("QA/", faq),
]
