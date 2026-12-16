from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase
from rest_framework_simplejwt.tokens import AccessToken

from project.asgi import application
from users.models import User

from .models import Message


class ChatWebSocketTestCase(TransactionTestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            "01011111111", "pass-1234", name="Alice", email="a@example.com", gender="F"
        )
        self.bob = User.objects.create_user(
            "01022222222", "pass-1234", name="Bob", email="b@example.com", gender="M"
        )
        self.admin = User.objects.create_superuser(
            "01000000000", "pass-1234", name="Admin", email="s@example.com"
        )

    def connect(self, path, user=None):
        query = f"?token={AccessToken.for_user(user)}" if user else ""
        return WebsocketCommunicator(
            application, f"/ws/{path}{query}", headers=[(b"origin", b"http://localhost")]
        )

    async def test_anonymous_is_rejected(self):
        connected, _ = await self.connect(f"chat/{self.alice.pk}/").connect()
        self.assertFalse(connected)

    async def test_user_cannot_join_another_users_room(self):
        connected, _ = await self.connect(f"chat/{self.alice.pk}/", self.bob).connect()
        self.assertFalse(connected)

    async def test_only_staff_can_join_admin_feed(self):
        connected, _ = await self.connect("chat-admin/", self.alice).connect()
        self.assertFalse(connected)

    async def test_message_reaches_user_and_admin_feed(self):
        user_socket = self.connect(f"chat/{self.alice.pk}/", self.alice)
        admin_feed = self.connect("chat-admin/", self.admin)
        self.assertTrue((await user_socket.connect())[0])
        self.assertTrue((await admin_feed.connect())[0])

        await user_socket.send_json_to({"text": "Hello", "sent_by_admin": True})

        echoed = (await user_socket.receive_json_from())["message"]
        forwarded = (await admin_feed.receive_json_from())["message"]
        self.assertEqual(echoed["text"], "Hello")
        self.assertEqual(forwarded["text"], "Hello")
        # The client can't pretend to be support.
        self.assertFalse(echoed["sent_by_admin"])
        self.assertEqual(await sync_to_async(Message.objects.count)(), 1)

        await user_socket.disconnect()
        await admin_feed.disconnect()

    async def test_admin_reply_reaches_user_live(self):
        user_socket = self.connect(f"chat/{self.alice.pk}/", self.alice)
        admin_socket = self.connect(f"chat/{self.alice.pk}/", self.admin)
        await user_socket.connect()
        await admin_socket.connect()

        await admin_socket.send_json_to({"text": "How can we help?"})
        received = (await user_socket.receive_json_from())["message"]
        self.assertEqual(received["text"], "How can we help?")
        self.assertTrue(received["sent_by_admin"])

        await user_socket.disconnect()
        await admin_socket.disconnect()
