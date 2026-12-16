from django.test import TestCase

from users.models import User


class UserModelTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="test@example.com", name="Test User", username="testuser", gender="Male", credits=0
        )

    def test_refund_credits(self):
        user_balance = self.user.credits
        balance_to_add = 200
        self.user.add_credits(balance_to_add)

        self.assertEqual(self.user.credits, balance_to_add + user_balance)

    def test_deduct_credits_exist(self):
        self.user.credits = 200
        self.user.save()
        user_balance = self.user.credits
        balance_to_deduct = 100
        self.user.deduct_credits(balance_to_deduct)

        self.assertEqual(self.user.credits, user_balance - balance_to_deduct)

    def test_deduct_credits_not_enough(self):
        self.user.credits = 50
        self.user.save()
        with self.assertRaises(ValueError):
            self.user.deduct_credits(self.user.credits + 2)

    def test_update_notification_token(self):
        token = "Hello"
        self.user.update_notification_token(token)

        self.assertEqual(self.user.notification_token, token)

    def test_remove_notification_token(self):
        self.user.remove_notification_token()
        self.assertIsNone(self.user.notification_token)


class UserDetailsAPITestCase(TestCase):
    def setUp(self):
        from rest_framework.test import APIClient

        self.alice = User.objects.create_user(
            "01011111111", "pass-1234", name="Alice", email="a@example.com", gender="F"
        )
        self.bob = User.objects.create_user(
            "01022222222", "pass-1234", name="Bob", email="b@example.com", gender="M"
        )
        self.client = APIClient()
        self.client.force_authenticate(self.alice)

    def test_can_read_own_profile(self):
        response = self.client.get(f"/users/{self.alice.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "Alice")

    def test_cannot_read_or_delete_another_user(self):
        self.assertEqual(self.client.get(f"/users/{self.bob.pk}").status_code, 404)
        self.assertEqual(self.client.delete(f"/users/{self.bob.pk}").status_code, 404)
        self.assertTrue(User.objects.filter(pk=self.bob.pk).exists())

    def test_cannot_change_own_credits(self):
        self.client.patch(f"/users/{self.alice.pk}", {"credits": "9999"}, format="json")
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.credits, 0)
