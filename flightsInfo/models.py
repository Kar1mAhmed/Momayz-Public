"""Static data that flights are generated from: buses, weekly time slots and packages."""

from django.db import models

from locations.models import Area


class Bus(models.Model):
    name = models.CharField(max_length=30)
    seats = models.SmallIntegerField()

    def __str__(self):
        return f"{self.name} ({self.seats})"


class Day(models.Model):
    DAY_CHOICES = [
        (day, day) for day in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    ]
    name = models.CharField(max_length=20, choices=DAY_CHOICES, unique=True)

    def __str__(self):
        return self.name


class Appointments(models.Model):
    """A weekly departure slot, e.g. "Sunday 07:30". Programs run at a set of these."""

    time = models.TimeField()
    day = models.ForeignKey(Day, on_delete=models.PROTECT)

    class Meta:
        ordering = ["day", "time"]
        unique_together = ("time", "day")

    def __str__(self):
        return f"{self.day} ({self.time.strftime('%I:%M %p')})"


class Package(models.Model):
    """A monthly subscription offered in a city: N trips for a fixed price."""

    name = models.CharField(max_length=30)
    city = models.ForeignKey(Area, on_delete=models.CASCADE)
    num_of_flights = models.SmallIntegerField()
    price = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        unique_together = ("name", "city")

    def __str__(self):
        return self.name
