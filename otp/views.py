from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import services


@api_view(["POST"])
def generate_otp(request):
    """
    Send a verification code to ``phone_number``.

    Pass ``"reset": true`` to get a code for an existing account (password
    reset); otherwise the number must not be registered yet (sign-up).
    """
    phone_number = request.data.get("phone_number", "")
    reset = request.data.get("reset") is True

    if not services.is_egyptian_number(phone_number):
        return Response({"detail": "Wrong phone number."}, status=status.HTTP_400_BAD_REQUEST)

    registered = services.phone_is_registered(phone_number)
    if registered and not reset:
        return Response({"detail": "الرقم مستخدم بالفعل."}, status=status.HTTP_409_CONFLICT)
    if reset and not registered:
        return Response({"detail": "User doesn't exist."}, status=status.HTTP_400_BAD_REQUEST)

    error = services.rate_limit_error(phone_number)
    if error:
        return Response({"detail": error}, status=status.HTTP_403_FORBIDDEN)

    if not services.send_otp(phone_number):
        return Response({"detail": "OTP send failed."}, status=status.HTTP_502_BAD_GATEWAY)
    return Response({"detail": "OTP sent successfully."}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def verify_otp(request):
    """Check a code before letting the user finish sign-up."""
    error = services.check_otp(request.data.get("phone_number", ""), request.data.get("code", ""))
    if error:
        return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)
    return Response({"detail": "Verified."}, status=status.HTTP_200_OK)
