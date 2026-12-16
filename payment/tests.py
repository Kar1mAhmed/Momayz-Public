import copy

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from users.models import User

from .models import Payment
from .services import compute_hmac

SECRET = "test-secret"

TRANSACTION = {
    "id": 1001,
    "amount_cents": 15000,
    "created_at": "2023-11-01T10:00:00",
    "currency": "EGP",
    "error_occured": False,
    "has_parent_transaction": False,
    "integration_id": 42,
    "is_3d_secure": True,
    "is_auth": False,
    "is_capture": False,
    "is_refunded": False,
    "is_standalone_payment": True,
    "is_voided": False,
    "order": {"id": 555},
    "owner": 7,
    "pending": False,
    "success": True,
    "source_data": {"pan": "2346", "sub_type": "MasterCard", "type": "card"},
    "payment_key_claims": {"billing_data": {"phone_number": "01012345678"}},
    "data": {"amount": 15000},
}


@override_settings(PAYMOB_HMAC_SECRET=SECRET)
class PaymobCallbackTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            "01012345678", "pass-1234", name="U", email="u@example.com", gender="M"
        )

    def callback(self, transaction, hmac_value):
        return self.client.post(f"/payment/?hmac={hmac_value}", {"obj": transaction}, format="json")

    def test_valid_signature_adds_credits(self):
        response = self.callback(TRANSACTION, compute_hmac(TRANSACTION, SECRET))
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.credits, 150)
        self.assertEqual(Payment.objects.count(), 1)

    def test_tampered_payload_is_rejected(self):
        signature = compute_hmac(TRANSACTION, SECRET)
        tampered = copy.deepcopy(TRANSACTION)
        tampered["amount_cents"] = 999999
        self.assertEqual(self.callback(tampered, signature).status_code, 401)
        self.user.refresh_from_db()
        self.assertEqual(self.user.credits, 0)

    def test_missing_signature_is_rejected(self):
        self.assertEqual(self.callback(TRANSACTION, "").status_code, 401)

    def test_retried_callback_is_applied_once(self):
        signature = compute_hmac(TRANSACTION, SECRET)
        self.callback(TRANSACTION, signature)
        self.callback(TRANSACTION, signature)
        self.user.refresh_from_db()
        self.assertEqual(self.user.credits, 150)
        self.assertEqual(Payment.objects.count(), 1)
