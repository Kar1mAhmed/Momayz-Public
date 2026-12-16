"""
Real-time support chat.

* Every user has one private room, ``chat_<user_id>``. The user and staff can join it.
* Staff also join ``chat_admin``, which receives every event from every room,
  so the support dashboard needs a single socket to see all conversations.

Messages are text, an image URL or a voice-note URL. Media files are uploaded
to Amazon S3 by the app (through API Gateway) and only their URLs pass through here.
"""

import json

from asgiref.sync import async_to_sync
from channels.generic.websocket import WebsocketConsumer
from channels.layers import get_channel_layer
from django.utils import timezone

from .models import Chat, Message
from .serializers import MessageSerializer

ADMIN_GROUP = "chat_admin"


def broadcast(group, payload):
    async_to_sync(get_channel_layer().group_send)(group, {"type": "chat.event", "message": payload})


class ChatConsumer(WebsocketConsumer):
    """``ws/chat/<user_id>/``: one user's conversation with support."""

    def connect(self):
        user = self.scope.get("user")
        room_user_id = str(self.scope["url_route"]["kwargs"]["user_id"])

        # Only the owner of the room or a staff member may join it.
        if not user or not user.is_authenticated or (str(user.pk) != room_user_id and not user.is_staff):
            self.close(code=4403)
            return

        self.chat, _ = Chat.objects.get_or_create(user_id=room_user_id)
        self.group = f"chat_{room_user_id}"
        async_to_sync(self.channel_layer.group_add)(self.group, self.channel_name)
        self.accept()

    def disconnect(self, code):
        if hasattr(self, "group"):
            async_to_sync(self.channel_layer.group_discard)(self.group, self.channel_name)

    def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or "{}")
        except json.JSONDecodeError:
            return

        if data.get("seen_by"):
            payload = self.mark_seen()
        else:
            payload = self.save_message(data)
        if payload is None:
            return

        broadcast(self.group, payload)
        broadcast(ADMIN_GROUP, payload)

    def chat_event(self, event):
        self.send(text_data=json.dumps({"message": event["message"]}))

    # ------------------------------------------------------------------ #
    def mark_seen(self):
        seen_by = "admin" if self.scope["user"].is_staff else "user"
        field = f"{seen_by}_last_seen"
        setattr(self.chat, field, timezone.now())
        self.chat.save(update_fields=[field])
        return {"seen_by": seen_by, "chat_id": self.chat.pk}

    def save_message(self, data):
        text, image, voice = data.get("text"), data.get("image"), data.get("voice")
        if not (text or image or voice):
            return None

        message = Message.objects.create(
            chat=self.chat,
            text=text,
            image=image,
            voice=voice,
            # Decided by who is connected, never by the client.
            sent_by_admin=self.scope["user"].is_staff,
        )
        return MessageSerializer(message).data


class AdminChatConsumer(WebsocketConsumer):
    """``ws/chat-admin/``: staff-only feed of every conversation."""

    def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated or not user.is_staff:
            self.close(code=4403)
            return
        async_to_sync(self.channel_layer.group_add)(ADMIN_GROUP, self.channel_name)
        self.accept()

    def disconnect(self, code):
        async_to_sync(self.channel_layer.group_discard)(ADMIN_GROUP, self.channel_name)

    def chat_event(self, event):
        self.send(text_data=json.dumps({"message": event["message"]}))
