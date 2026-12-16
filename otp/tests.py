import datetime

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from users.models import User

from .models import OTP
from .services import MAX_OTPS_PER_HOUR, generate_code, is_egyptian_number

PHONE = "01012345678"


class OTPServicesTestCase(TestCase):
    def test_egyptian_numbers(self):
        for number in ("01012345678", "01112345678", "01212345678", "01512345678"):
            self.assertTrue(is_egyptian_number(number))
        for number in ("01312345678", "0101234567", "+201012345678", ""):
            self.assertFalse(is_egyptian_number(number))

    def test_codes_are_six_random_digits(self):
        codes = {generate_code() for _ in range(20)}
        self.assertTrue(all(len(code) == 6 and code.isdigit() for code in codes))
        self.assertGreater(len(codes), 1)

    @override_settings(OTP_DEMO_CODE="555555")
    def test_demo_code(self):
        self.assertEqual(generate_code(), "555555")


@override_settings(OTP_DEMO_CODE="123456")
class OTPFlowTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_generate_then_verify(self):
        response = self.client.post("/otp/generate/", {"phone_number": PHONE}, format="json")
        self.assertEqual(response.status_code, 201)

        wrong = self.client.post("/otp/verify/", {"phone_number": PHONE, "code": "000000"}, format="json")
        self.assertEqual(wrong.status_code, 400)

        right = self.client.post("/otp/verify/", {"phone_number": PHONE, "code": "123456"}, format="json")
        self.assertEqual(right.status_code, 200)

    def test_expired_code_is_rejected(self):
        self.client.post("/otp/generate/", {"phone_number": PHONE}, format="json")
        OTP.objects.update(created_at=datetime.datetime.now() - datetime.timedelta(minutes=16))
        response = self.client.post("/otp/verify/", {"phone_number": PHONE, "code": "123456"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_rate_limit(self):
        for _ in range(MAX_OTPS_PER_HOUR):
            self.client.post("/otp/generate/", {"phone_number": PHONE}, format="json")
        response = self.client.post("/otp/generate/", {"phone_number": PHONE}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_registered_number_needs_reset_flag(self):
        User.objects.create_user(PHONE, "old-pass-123", name="U", email="u@example.com", gender="M")
        self.assertEqual(
            self.client.post("/otp/generate/", {"phone_number": PHONE}, format="json").status_code, 409
        )
        self.assertEqual(
            self.client.post(
                "/otp/generate/", {"phone_number": PHONE, "reset": True}, format="json"
            ).status_code,
            201,
        )

    def test_password_reset(self):
        user = User.objects.create_user(PHONE, "old-pass-123", name="U", email="u@example.com", gender="M")
        self.client.post("/otp/generate/", {"phone_number": PHONE, "reset": True}, format="json")

        response = self.client.post(
            "/users/rest-password/",
            {"username": PHONE, "password": "new-pass-456", "password2": "new-pass-456", "otp": "123456"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password("new-pass-456"))
