"""
Celery application and the periodic schedule that keeps the system running.

Beat schedule:
* ``midnight``            - daily housekeeping and generating flights 30 days ahead.
* ``flight_notification`` - every 30 minutes during operating hours, push a
  reminder to every passenger whose flight leaves within the next half hour.
"""

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")

app = Celery("project")
app.config_from_object("django.conf:settings", namespace="CELERY")

app.conf.beat_schedule = {
    "flight_notification": {
        "task": "settings.tasks.flight_notification",
        "schedule": crontab(minute="*/30", hour="6-18"),
    },
    "midnight_run": {
        "task": "settings.tasks.midnight",
        "schedule": crontab(minute=0, hour=0),
    },
}

app.autodiscover_tasks()
