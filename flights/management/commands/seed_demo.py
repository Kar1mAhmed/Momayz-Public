"""
Fill an empty database with a small, realistic network so the API can be tried
right away: three towns linked to the university, weekday departures, monthly
packages, a demo passenger, an admin and 30 days of generated flights.

    python manage.py seed_demo
"""

import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from flights.models import Program
from flights.services import generate_flights_for_next_days
from flightsInfo.models import Appointments, Bus, Day, Package
from locations.models import Area, Govern
from settings.models import QA
from users.models import User

TOWNS = ["أبوتيج", "ديروط", "البداري"]
UNIVERSITY = "الجامعة"
WORKING_DAYS = ["Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"]
OUTBOUND_TIMES = ["07:00", "08:30"]
RETURN_TIMES = ["14:00", "16:30"]
PACKAGES = [("يومين في الأسبوع", 16, 500), ("3 أيام في الأسبوع", 24, 720), ("5 أيام في الأسبوع", 40, 1100)]

DEMO_PASSENGER = ("01012345678", "momayz-demo")
DEMO_ADMIN = ("01000000000", "momayz-admin")


class Command(BaseCommand):
    help = "Seed the database with demo data (development only)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DJANGO_DEBUG=true.")
        if Program.objects.exists():
            raise CommandError("The database already has programs; seed_demo expects an empty database.")

        with transaction.atomic():
            self.seed()
        generate_flights_for_next_days(30)

        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"  Passenger: {DEMO_PASSENGER[0]} / {DEMO_PASSENGER[1]}")
        self.stdout.write(f"  Admin:     {DEMO_ADMIN[0]} / {DEMO_ADMIN[1]}  (/admin/)")

    def seed(self):
        govern = Govern.objects.create(name="أسيوط")
        university = Area.objects.create(name=UNIVERSITY, govern=govern, city=False)
        bus = Bus.objects.create(name="Mini bus", seats=14)

        days = [Day.objects.get_or_create(name=name)[0] for name in WORKING_DAYS]
        outbound = [Appointments.objects.create(day=d, time=t) for d in days for t in OUTBOUND_TIMES]
        inbound = [Appointments.objects.create(day=d, time=t) for d in days for t in RETURN_TIMES]

        for index, town_name in enumerate(TOWNS):
            town = Area.objects.create(name=town_name, govern=govern, city=True)
            price = 25 + 5 * index
            duration = datetime.timedelta(minutes=30 + 10 * index)

            to_uni = Program.objects.create(
                govern=govern, move_from=town, move_to=university, bus=bus, price=price, duration=duration
            )
            to_uni.move_at.set(outbound)
            back = Program.objects.create(
                govern=govern, move_from=university, move_to=town, bus=bus, price=price, duration=duration
            )
            back.move_at.set(inbound)

            for name, flights, package_price in PACKAGES:
                Package.objects.create(name=name, num_of_flights=flights, price=package_price, city=town)

        first_town = Area.objects.get(name=TOWNS[0])
        User.objects.create_user(
            DEMO_PASSENGER[0],
            DEMO_PASSENGER[1],
            name="Demo Student",
            email="student@example.com",
            gender="F",
            city=first_town,
            credits=1000,
        )
        User.objects.create_superuser(
            DEMO_ADMIN[0], DEMO_ADMIN[1], name="Support", email="admin@example.com", gender="M"
        )

        QA.objects.create(Q="كيف أشحن رصيدي؟", A="من شاشة الرصيد اختر طريقة الدفع وأدخل المبلغ.")
        QA.objects.create(Q="هل يمكنني تعديل موعد رحلتي؟", A="نعم، حتى يوم قبل موعد الرحلة.")
