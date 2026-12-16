from datetime import datetime, timedelta

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F

from flightsInfo.models import Appointments, Bus
from locations.models import Area, Govern


class FlightFull(ValueError):
    """Raised when a flight has no seat left."""


class Program(models.Model):
    """
    A recurring route (A -> B) with a bus, a price and the weekly slots it runs
    at. The nightly job turns every program into concrete ``Flight`` rows.
    """

    govern = models.ForeignKey(Govern, on_delete=models.PROTECT, default=1)
    move_from = models.ForeignKey(Area, on_delete=models.PROTECT, related_name="move_from")
    move_to = models.ForeignKey(Area, on_delete=models.PROTECT, related_name="move_to")
    move_at = models.ManyToManyField(Appointments)
    bus = models.ForeignKey(Bus, on_delete=models.PROTECT)
    duration = models.DurationField(default=timedelta(minutes=30))
    price = models.DecimalField(max_digits=8, decimal_places=2)
    # Uncheck to stop the nightly job from generating new flights for this route.
    auto_create = models.BooleanField(default=True)

    class Meta:
        unique_together = ("move_from", "move_to")

    def __str__(self):
        return f"{self.move_from} إلي {self.move_to}"


class Flight(models.Model):
    """One bus trip on a given date and time, with live seat counting."""

    program = models.ForeignKey(Program, on_delete=models.PROTECT)
    date = models.DateField()
    time = models.TimeField(default="00:00:00")
    taken_seats = models.SmallIntegerField(default=0, validators=[MinValueValidator(0)])
    total_seats = models.SmallIntegerField(default=0, validators=[MinValueValidator(0)])
    notified = models.BooleanField(default=False)

    class Meta:
        unique_together = ("time", "program", "date")
        ordering = ["date", "time"]

    def __str__(self):
        return f"{self.program} ({self.date} | {self.time})"

    def save(self, *args, **kwargs):
        if not self.pk:
            first_slot = self.program.move_at.first()
            if str(self.time) == "00:00:00" and first_slot:
                self.time = first_slot.time
            if not self.total_seats:
                self.total_seats = self.program.bus.seats
        super().save(*args, **kwargs)

    @property
    def arrive_at(self):
        return (datetime.combine(self.date, self.time) + self.program.duration).time()

    def is_full(self) -> bool:
        return self.taken_seats >= self.total_seats

    # ------------------------------------------------------------------ #
    # Seat counting
    #
    # Both methods are a single conditional UPDATE. The database checks the
    # limit and changes the counter in one step, so concurrent bookings
    # can't push a flight past capacity (no read-modify-write race).
    # ------------------------------------------------------------------ #
    def increment_taken_seats(self) -> None:
        updated = Flight.objects.filter(pk=self.pk, taken_seats__lt=F("total_seats")).update(
            taken_seats=F("taken_seats") + 1
        )
        if not updated:
            raise FlightFull("Flight is full.")
        self.refresh_from_db(fields=["taken_seats"])

    def decrement_taken_seats(self) -> None:
        updated = Flight.objects.filter(pk=self.pk, taken_seats__gt=0).update(
            taken_seats=F("taken_seats") - 1
        )
        if not updated:
            raise ValueError("Flight has no taken seats.")
        self.refresh_from_db(fields=["taken_seats"])
