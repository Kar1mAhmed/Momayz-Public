"""
Paymob transaction callbacks.

Paymob signs every callback with HMAC-SHA512 over a fixed, ordered list of
fields from the transaction object. We rebuild that string, sign it with our
secret and compare it in constant time before trusting anything in the payload.
https://docs.paymob.com/docs/transaction-callbacks#hmac-calculation
"""

import hashlib
import hmac

from django.conf import settings

# Order matters: this is the order Paymob concatenates the values in.
HMAC_FIELDS = [
    "amount_cents",
    "created_at",
    "currency",
    "error_occured",
    "has_parent_transaction",
    "id",
    "integration_id",
    "is_3d_secure",
    "is_auth",
    "is_capture",
    "is_refunded",
    "is_standalone_payment",
    "is_voided",
    "order.id",
    "owner",
    "pending",
    "source_data.pan",
    "source_data.sub_type",
    "source_data.type",
    "success",
]


def _lookup(obj: dict, dotted_key: str):
    for key in dotted_key.split("."):
        obj = obj[key]
    return obj


def _as_text(value) -> str:
    # Paymob lowercases booleans ("true"/"false").
    return str(value).lower() if isinstance(value, bool) else str(value)


def compute_hmac(transaction: dict, secret: str) -> str:
    message = "".join(_as_text(_lookup(transaction, field)) for field in HMAC_FIELDS)
    return hmac.new(secret.encode(), message.encode(), hashlib.sha512).hexdigest()


def is_authentic(transaction: dict, received_hmac: str | None) -> bool:
    secret = settings.PAYMOB_HMAC_SECRET
    if not secret or not received_hmac:
        return False
    try:
        expected = compute_hmac(transaction, secret)
    except (KeyError, TypeError):
        return False
    return hmac.compare_digest(expected, received_hmac)
