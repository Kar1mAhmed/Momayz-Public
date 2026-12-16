"""Periodic jobs, scheduled in ``project/celery.py``."""

import datetime

from celery import shared_task

from flights.models import Flight
from flights.services import delete_old_flights, generate_flights_for_date
from otp.services import delete_old_otps
from project.timeutils import local_now, local_today
from reservations.models import Reservation
from reservations.services import delete_old_reservations
from users.models import User

SCHEDULE_DAYS_AHEAD = 30
KEEP_HISTORY_DAYS = 30
NOTIFY_BEFORE = datetime.timedelta(minutes=32)  # a little over the 30-minute beat interval


@shared_task
def midnight():
    """Nightly housekeeping, then open bookings for the day 30 days from now."""
    delete_old_reservations(KEEP_HISTORY_DAYS)
    delete_old_flights(KEEP_HISTORY_DAYS)
    delete_old_otps()
    generate_flights_for_date(local_today() + datetime.timedelta(days=SCHEDULE_DAYS_AHEAD))


@shared_task
def flight_notification():
    """Remind every passenger whose flight leaves within the next half hour."""
    now = local_now()
    soon = (datetime.datetime.combine(now.date(), now.time()) + NOTIFY_BEFORE).time()

    for flight in Flight.objects.filter(date=now.date(), time__lt=soon, notified=False):
        notify_passengers(flight)
        flight.notified = True
        flight.save(update_fields=["notified"])


def notify_passengers(flight):
    passengers = User.objects.filter(id__in=Reservation.objects.filter(flight=flight).values("user"))
    body = f"ستنطلق رحلتك من {flight.program.move_from} إلي {flight.program.move_to} قريبا."
    for user in passengers:
        user.send_notification(body)
