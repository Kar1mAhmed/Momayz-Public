from dj_rest_auth.views import LoginView, LogoutView
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.generics import RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from otp.services import check_otp

from .models import User
from .serializers import ProfileSerializer


class UserDetails(RetrieveUpdateDestroyAPIView):
    """Read, update or delete your own account. Other users' accounts are not reachable."""

    permission_classes = [IsAuthenticated]
    serializer_class = ProfileSerializer

    def get_queryset(self):
        return User.objects.filter(pk=self.request.user.pk)


class CustomLoginView(LoginView):
    """Standard JWT login that also stores the device's push-notification token."""

    def post(self, request, *args, **kwargs):
        self.request = request
        self.serializer = self.get_serializer(data=request.data)
        self.serializer.is_valid(raise_exception=True)
        self.login()
        response = self.get_response()

        token = request.data.get("notification_token")
        if token and "access" in response.data:
            self.user.update_notification_token(token)
            response.data["user"]["notification_token"] = token
        return response


class CustomLogoutView(LogoutView):
    """Logout that stops push notifications to this device."""

    def post(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            request.user.remove_notification_token()
        return self.logout(request)


@api_view(["POST"])
def reset_password(request):
    """Set a new password after proving ownership of the phone number with an OTP."""
    phone_number = request.data.get("username")
    password = request.data.get("password")
    password2 = request.data.get("password2")
    code = request.data.get("otp")

    if not all([phone_number, password, password2, code]):
        return Response(
            {"detail": "username, password, password2 and otp are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if password != password2:
        return Response({"detail": "Passwords don't match."}, status=status.HTTP_400_BAD_REQUEST)

    error = check_otp(phone_number, code)
    if error:
        return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)

    user = User.objects.filter(username=phone_number).first()
    if user is None:
        return Response({"detail": "No user with this phone number."}, status=status.HTTP_404_NOT_FOUND)

    user.set_password(password)
    user.save(update_fields=["password"])
    return Response({"detail": "Password reset successfully."}, status=status.HTTP_200_OK)
