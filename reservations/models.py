from django.db import models, transaction

from flights.models import Flight, FlightFull
from flightsInfo.models import Package
from project.timeutils import local_now
from users.models import User


class Reservation(models.Model):
    """
    One seat on one flight.

    Creating a reservation is a single transaction that picks a seat, charges
    the user (unless the seat is part of a prepaid subscription) and updates
    the flight's seat counter. If any step fails, nothing is saved.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, db_index=True)
    flight = models.ForeignKey(Flight, on_delete=models.DO_NOTHING, db_index=True)
    reserved_at = models.DateTimeField(auto_now_add=True)
    seat_number = models.SmallIntegerField()
    subscription = models.ForeignKey(
        "Subscription",
        related_name="subscription",
        on_delete=models.DO_NOTHING,
        null=True,
        blank=True,
        db_index=True,
    )

    class Meta:
        ordering = ["flight__date", "flight__time"]
        # The database itself guarantees no seat is ever sold twice.
        unique_together = ("flight", "seat_number")

    def __str__(self):
        return f"Reservation of {self.user.name} on {self.flight}"

    # ------------------------------------------------------------------ #
    # Booking
    # ------------------------------------------------------------------ #
    def save(self, *args, **kwargs):
        if self.pk:
            return super().save(*args, **kwargs)

        with transaction.atomic():
            # Lock the flight row so concurrent bookings pick seats one at a time.
            locked_flight = Flight.objects.select_for_update().get(pk=self.flight_id)
            seat_number = self.free_seat(locked_flight, self.user)
            if seat_number is None:
                raise FlightFull("Flight is full.")

            if self.subscription is None:
                self.user.deduct_credits(self.flight.program.price)
            self.flight.increment_taken_seats()
            self.seat_number = seat_number
            return super().save(*args, **kwargs)

    def delete(self, refund=True, *args, **kwargs):
        """Cancel the reservation, free the seat and refund what was paid for it."""
        with transaction.atomic():
            self.flight.decrement_taken_seats()
            if refund:
                self.user.add_credits(self.paid_amount())
            return super().delete(*args, **kwargs)

    def paid_amount(self):
        if self.subscription:
            package = self.subscription.package
            return package.price / package.num_of_flights
        return self.flight.program.price

    def replace(self, new_flight_id):
        """Move this reservation to another flight on the same route."""
        new_flight = Flight.objects.select_related("program").get(pk=new_flight_id)

        if (new_flight.program.move_from_id, new_flight.program.move_to_id) != (
            self.flight.program.move_from_id,
            self.flight.program.move_to_id,
        ):
            raise ValueError("The flight should have the same destinations.")

        with transaction.atomic():
            locked_flight = Flight.objects.select_for_update().get(pk=new_flight.pk)
            seat_number = self.free_seat(locked_flight, self.user)
            if seat_number is None:
                raise FlightFull("Flight is full.")

            new_flight.increment_taken_seats()
            self.flight.decrement_taken_seats()
            self.flight = new_flight
            self.seat_number = seat_number
            self.save()
        return self

    @staticmethod
    def free_seat(flight, user):
        """
        Pick a free seat, seating women from the front of the bus and men from
        the back. Seats freed by cancellations are reused, so we look at the
        seats actually taken rather than trusting a counter.
        """
        if flight.is_full():
            return None

        taken = set(Reservation.objects.filter(flight=flight).values_list("seat_number", flat=True))
        seats = range(1, flight.total_seats + 1)
        if not user.is_female:
            seats = reversed(seats)
        return next((seat for seat in seats if seat not in taken), None)


class SubscriptionFailed(ValueError):
    """Raised when a package can't be booked. ``flight`` is the flight that failed, if any."""

    def __init__(self, message, flight=None):
        super().__init__(message)
        self.flight = flight


class SubscriptionManager(models.Manager):
    def subscribe(self, user, package, flights):
        """
        Book every flight of a monthly package and charge the package price,
        all or nothing.
        """
        with transaction.atomic():
            subscription = self.create(package=package, user=user)
            reservations = []
            for flight in flights:
                try:
                    reservations.append(
                        Reservation.objects.create(user=user, flight=flight, subscription=subscription)
                    )
                except FlightFull:
                    raise SubscriptionFailed("Flight is full.", flight=flight)

            try:
                user.deduct_credits(package.price)
            except ValueError:
                raise SubscriptionFailed("Not enough credits.")

            subscription.reservations.set(reservations)
            subscription.collect_flights_info()
        return subscription


class Subscription(models.Model):
    """A monthly package bought by a user: a fixed set of reservations paid up front."""

    package = models.ForeignKey(Package, on_delete=models.PROTECT)
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_index=True)
    first_flight_date = models.DateField(null=True, blank=True)
    last_flight_date = models.DateField(null=True, blank=True)
    reservations = models.ManyToManyField(Reservation, related_name="reservations")

    objects = SubscriptionManager()

    def __str__(self):
        return f"{self.package.name} of {self.user.name}"

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            for reservation in self.reservations.all():
                reservation.delete()
            return super().delete(*args, **kwargs)

    def collect_flights_info(self):
        dates = self.reservations.values_list("flight__date", flat=True)
        self.first_flight_date = min(dates, default=None)
        self.last_flight_date = max(dates, default=None)
        self.save(update_fields=["first_flight_date", "last_flight_date"])

    def remaining_flights_count(self):
        now = local_now()
        upcoming = models.Q(flight__date__gt=now.date()) | models.Q(
            flight__date=now.date(), flight__time__gt=now.time()
        )
        return self.reservations.filter(upcoming).count()

    def passed_flights_count(self):
        return self.package.num_of_flights - self.remaining_flights_count()

    def total_flights_count(self):
        return self.package.num_of_flights
