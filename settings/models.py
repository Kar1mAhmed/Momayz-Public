from django.db import models


class QA(models.Model):
    """A frequently asked question shown in the app's settings screen."""

    Q = models.CharField(max_length=500)
    A = models.TextField()

    class Meta:
        verbose_name = "FAQ"
        verbose_name_plural = "FAQ"

    def __str__(self):
        return self.Q
