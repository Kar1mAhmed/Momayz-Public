"""
Phone verification with one-time codes.

Flow: ``generate`` -> SMS -> ``verify`` (sign-up) or ``users/rest-password/``
(password reset). Sending is rate limited per phone number to stop SMS abuse.
"""

import datetime
import re
import secrets

from django.conf import settings
from django.utils import timezone

from users.models import User

from .models import OTP
from .sms import send_sms_otp

# Rate limits per phone number.
MAX_OTPS_TOTAL = 20
MAX_OTPS_PER_DAY = 10
MAX_OTPS_PER_HOUR = 5

EGYPTIAN_MOBILE = re.compile(r"^01[0125]\d{8}$")


def is_egyptian_number(phone_number: str) -> bool:
    return bool(EGYPTIAN_MOBILE.match(phone_number or ""))


def phone_is_registered(phone_number: str) -> bool:
    return User.objects.filter(username=phone_number).exists()


def rate_limit_error(phone_number: str) -> str | None:
    """Return an error message if this number has asked for too many codes."""
    now = timezone.now()
    otps = OTP.objects.filter(phone_number=phone_number)

    if otps.count() >= MAX_OTPS_TOTAL:
        return "Phone number exceeded the total OTP limit."
    if otps.filter(created_at__date=now.date()).count() >= MAX_OTPS_PER_DAY:
        return "Phone number exceeded today's OTP limit, try again tomorrow."
    if otps.filter(created_at__gte=now - datetime.timedelta(hours=1)).count() >= MAX_OTPS_PER_HOUR:
        return "Phone number exceeded this hour's OTP limit, try again later."
    return None


def generate_code() -> str:
    if settings.OTP_DEMO_CODE:
        return settings.OTP_DEMO_CODE
    return f"{secrets.randbelow(10**6):06d}"


def send_otp(phone_number: str) -> bool:
    code = generate_code()
    if not send_sms_otp(phone_number, code):
        return False
    OTP.objects.create(phone_number=phone_number, code=code)
    return True


def check_otp(phone_number: str, code: str) -> str | None:
    """Validate the latest code sent to ``phone_number``. Returns an error or None."""
    latest = OTP.objects.filter(phone_number=phone_number).order_by("-created_at").first()
    if latest is None:
        return "No OTP found for this phone number."
    if not secrets.compare_digest(latest.code, str(code)):
        return "Wrong OTP."
    if latest.is_expired():
        return "OTP expired."
    return None


def delete_old_otps(days: int = 1) -> None:
    OTP.objects.filter(created_at__lt=timezone.now() - datetime.timedelta(days=days)).delete()
