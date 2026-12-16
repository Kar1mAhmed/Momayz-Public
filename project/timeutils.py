"""
Time helpers.

The whole service runs on Cairo local time (``USE_TZ = False``), so every
"today" and "now" in the business logic goes through these two functions.
"""

import datetime
from zoneinfo import ZoneInfo

from django.utils import timezone

CAIRO = ZoneInfo("Africa/Cairo")


def local_now() -> datetime.datetime:
    """Current Cairo date and time."""
    return timezone.now().astimezone(CAIRO)


def local_today() -> datetime.date:
    """Current Cairo date."""
    return local_now().date()
