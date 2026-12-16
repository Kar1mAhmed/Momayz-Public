from django.db import models
from django.db.models import ProtectedError


class Govern(models.Model):
    """An Egyptian governorate."""

    name = models.CharField(max_length=30, unique=True)

    def __str__(self):
        return self.name

    def delete(self, *args, **kwargs):
        # Areas cascade at the database level; refuse here instead so an admin
        # can't wipe a governorate's areas by accident.
        if self.area_set.exists():
            raise ProtectedError("Delete this governorate's areas first.", set(self.area_set.all()))
        return super().delete(*args, **kwargs)


class Area(models.Model):
    """
    A stop inside a governorate. ``city=True`` marks the home towns users can
    pick at sign-up; ``city=False`` marks destinations such as the university.
    """

    name = models.CharField(max_length=30, unique=True)
    govern = models.ForeignKey(Govern, on_delete=models.CASCADE)
    city = models.BooleanField(default=True)

    class Meta:
        unique_together = ["name", "govern"]

    def __str__(self):
        return self.name
