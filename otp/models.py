import datetime

from django.db import models
from django.utils import timezone


class OTP(models.Model):
    """A one-time code sent by SMS to verify a phone number."""

    EXPIRATION = datetime.timedelta(minutes=15)

    phone_number = models.CharField(max_length=11)
    created_at = models.DateTimeField(auto_now_add=True)
    code = models.CharField(max_length=6)

    def __str__(self):
        return f"OTP for {self.phone_number} at {self.created_at:%Y-%m-%d %H:%M}"

    def is_expired(self) -> bool:
        return timezone.now() - self.created_at >= self.EXPIRATION
