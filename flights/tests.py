from django.test import TestCase

from flights.models import Flight, Program
from flightsInfo.models import Appointments, Bus, Day
from locations.models import Area, Govern
from users.models import User


class FlightModelTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="test@example.com", name="Test User", username="testuser", gender="Male", credits=100
        )
        self.govern = Govern.objects.create(name="Test Govern")

        self.move_from_area = Area.objects.create(name="From Area", govern=self.govern)
        self.move_to_area = Area.objects.create(name="To Area", govern=self.govern)

        self.bus = Bus.objects.create(name="Test Bus", seats=10)

        self.day1 = Day.objects.create(name="Monday")
        self.appointment = Appointments.objects.create(time="12:00:00", day=self.day1)

        self.program1 = Program.objects.create(
            govern=self.govern,
            move_from=self.move_from_area,
            move_to=self.move_to_area,
            bus=self.bus,
            price=50,
        )

        self.program1.move_at.add(self.appointment)
        self.flight = Flight.objects.create(program=self.program1, date="2023-10-20")

    def test_increment_taken_seats(self):
        self.flight.taken_seats = self.flight.total_seats - 1
        self.flight.save()
        current_taken_seats = self.flight.taken_seats
        self.flight.increment_taken_seats()

        self.assertEqual(self.flight.taken_seats, current_taken_seats + 1)

    def test_increment_taken_seats_full(self):
        self.flight.taken_seats = self.flight.total_seats
        self.flight.save()
        self.flight.refresh_from_db()
        with self.assertRaises(ValueError):
            self.flight.increment_taken_seats()

    def test_decrement_taken_seats(self):
        self.flight.taken_seats = 1
        self.flight.save()
        current_taken_seats = self.flight.taken_seats
        self.flight.decrement_taken_seats()
        self.flight.refresh_from_db()

        self.assertEqual(current_taken_seats - 1, self.flight.taken_seats)

    def test_decrement_taken_seats_empty(self):
        self.flight.taken_seats = 0
        self.flight.refresh_from_db()
        with self.assertRaises(ValueError):
            self.flight.decrement_taken_seats()

    def test_flight_is_full(self):
        self.flight.taken_seats = self.flight.total_seats
        self.assertTrue(self.flight.is_full())

    def test_flight_not_full(self):
        self.flight.taken_seats = self.flight.total_seats - 1
        self.flight.save()
        self.flight.refresh_from_db()

        self.assertFalse(self.flight.is_full())


class FlightGenerationTestCase(TestCase):
    def setUp(self):
        govern = Govern.objects.create(name="G")
        self.a = Area.objects.create(name="A", govern=govern)
        self.b = Area.objects.create(name="B", govern=govern)
        self.bus = Bus.objects.create(name="Bus", seats=14)
        sunday = Day.objects.create(name="Sunday")
        self.slots = [
            Appointments.objects.create(time="07:30:00", day=sunday),
            Appointments.objects.create(time="15:00:00", day=sunday),
        ]

    def make_program(self, **extra):
        program = Program.objects.create(
            govern_id=self.a.govern_id, move_from=self.a, move_to=self.b, bus=self.bus, price=20, **extra
        )
        program.move_at.set(self.slots)
        return program

    def test_one_flight_per_slot_on_matching_weekday(self):
        import datetime

        from flights.services import generate_flights_for_date

        self.make_program()
        sunday, monday = datetime.date(2023, 11, 5), datetime.date(2023, 11, 6)
        generate_flights_for_date(sunday)
        generate_flights_for_date(sunday)  # idempotent
        generate_flights_for_date(monday)

        self.assertEqual(Flight.objects.filter(date=sunday).count(), 2)
        self.assertEqual(Flight.objects.filter(date=monday).count(), 0)
        self.assertEqual(Flight.objects.first().total_seats, 14)

    def test_programs_with_auto_create_off_are_skipped(self):
        import datetime

        from flights.services import generate_flights_for_date

        self.make_program(auto_create=False)
        generate_flights_for_date(datetime.date(2023, 11, 5))
        self.assertEqual(Flight.objects.count(), 0)

    def test_stale_object_cannot_overbook(self):
        """Two copies of the same flight (two requests) can't both take the last seat."""
        from flights.models import FlightFull

        flight = Flight.objects.create(program=self.make_program(), date="2023-11-05", total_seats=1)
        request_1 = Flight.objects.get(pk=flight.pk)
        request_2 = Flight.objects.get(pk=flight.pk)

        request_1.increment_taken_seats()
        with self.assertRaises(FlightFull):
            request_2.increment_taken_seats()
        flight.refresh_from_db()
        self.assertEqual(flight.taken_seats, 1)
