"""Generating flights from programs, and cleaning up old ones."""

import datetime

from project.timeutils import local_today

from .models import Flight, Program


def generate_flights_for_program(program: Program, date: datetime.date) -> None:
    """Create a flight for every weekly slot of ``program`` that falls on ``date``."""
    day_name = date.strftime("%A")
    for slot in program.move_at.filter(day__name=day_name):
        Flight.objects.get_or_create(program=program, date=date, time=slot.time)


def generate_flights_for_date(date: datetime.date) -> None:
    for program in Program.objects.filter(auto_create=True):
        generate_flights_for_program(program, date)


def generate_flights_for_next_days(days: int = 30) -> None:
    """Fill the schedule for the coming ``days`` days (used to bootstrap a fresh database)."""
    today = local_today()
    for offset in range(days):
        generate_flights_for_date(today + datetime.timedelta(days=offset))


def delete_old_flights(days: int = 1) -> None:
    Flight.objects.filter(date__lt=local_today() - datetime.timedelta(days=days)).delete()
