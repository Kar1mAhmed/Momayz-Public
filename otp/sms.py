"""OTP delivery through the SMS Misr gateway (https://smsmisr.com)."""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

SMS_MISR_OTP_URL = "https://smsmisr.com/api/OTP/"
SMS_MISR_SUCCESS = "4901"


def send_sms_otp(phone_number: str, code: str) -> bool:
    """
    Send ``code`` to ``phone_number``. Returns True on success.

    When the gateway credentials are not configured (local development),
    the code is logged instead of sent.
    """
    config = settings.SMS_MISR
    if not config["USERNAME"]:
        logger.info("SMS gateway not configured. OTP for %s is %s", phone_number, code)
        return True

    params = {
        "environment": config["ENVIRONMENT"],
        "username": config["USERNAME"],
        "password": config["PASSWORD"],
        "sender": config["SENDER"],
        "template": config["TEMPLATE"],
        "mobile": "2" + phone_number,  # 01xxxxxxxxx -> 201xxxxxxxxx
        "otp": code,
    }
    try:
        response = requests.post(SMS_MISR_OTP_URL, params=params, timeout=10)
        response.raise_for_status()
        result = response.json().get("code")
    except (requests.RequestException, ValueError):
        logger.exception("Sending OTP to %s failed", phone_number)
        return False

    if result != SMS_MISR_SUCCESS:
        logger.error("SMS Misr rejected OTP to %s with code %s", phone_number, result)
        return False
    return True
