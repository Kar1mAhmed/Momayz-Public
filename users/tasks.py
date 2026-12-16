"""Push notifications through Firebase Cloud Messaging."""

import logging

import requests
from celery import shared_task
from django.conf import settings

logger = logging.getLogger(__name__)

FCM_URL = "https://fcm.googleapis.com/fcm/send"


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_push_notification(self, token: str, body: str, data: dict | None = None):
    """Send one notification to one device. Retries on network errors."""
    if not settings.FCM_SERVER_KEY:
        logger.info("FCM_SERVER_KEY not set; skipping notification: %s", body)
        return

    payload = {
        "to": token,
        "notification": {"title": "Momayz", "body": body, "android_channel_id": "2"},
        "data": data,
        "priority": "high",
    }
    headers = {"Authorization": f"key={settings.FCM_SERVER_KEY}"}

    try:
        response = requests.post(FCM_URL, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise self.retry(exc=exc)
