from django.urls import include, path

from .views import CustomLoginView, CustomLogoutView, UserDetails, reset_password

urlpatterns = [
    path("login/", CustomLoginView.as_view()),
    path("logout/", CustomLogoutView.as_view()),
    path("registration/", include("dj_rest_auth.registration.urls")),
    path("rest-password/", reset_password),
    path("", include("dj_rest_auth.urls")),
    path("<str:pk>", UserDetails.as_view()),
]
