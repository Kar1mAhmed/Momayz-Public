"""Helpers for booking monthly packages and cleaning up old reservations."""

import datetime

from django.utils.dateparse import parse_date

from flights.models import Flight
from project.timeutils import local_today

from .models import Reservation

WEEKS_PER_PACKAGE = 4
FLIGHTS_PER_DAY = 2  # outbound + return


def package_flights(user, days):
    """
    Resolve the flights a package covers.

    ``days`` is what the user picked in the app, one entry per weekday::

        [{"day": "2023-11-05", "go_at": "07:30", "return_at": "15:00"}, ...]

    Each entry is repeated for four consecutive weeks, giving an outbound and a
    return flight per date. Returns ``None`` if any of those flights doesn't exist.
    """
    flights = []
    for day in days:
        first_date = parse_date(day["day"])
        for week in range(WEEKS_PER_PACKAGE):
            date = first_date + datetime.timedelta(weeks=week)
            outbound = Flight.objects.filter(
                date=date, program__move_from=user.city, time=day["go_at"]
            ).first()
            inbound = Flight.objects.filter(
                date=date, program__move_to=user.city, time=day["return_at"]
            ).first()
            if outbound is None or inbound is None:
                return None
            flights += [outbound, inbound]
    return flights


def delete_old_reservations(days: int = 1) -> None:
    """Remove reservations of flights that left more than ``days`` days ago (no refund)."""
    Reservation.objects.filter(flight__date__lt=local_today() - datetime.timedelta(days=days)).delete()
