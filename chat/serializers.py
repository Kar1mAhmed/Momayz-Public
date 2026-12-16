from rest_framework import serializers

from .models import Chat, Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = "__all__"


class ChatSerializer(serializers.ModelSerializer):
    """A conversation as listed in the support dashboard."""

    user_name = serializers.CharField(source="user.name")
    last_message = serializers.SerializerMethodField()
    unread_admin = serializers.SerializerMethodField()
    unread_user = serializers.SerializerMethodField()

    class Meta:
        model = Chat
        fields = "__all__"

    def get_last_message(self, chat):
        message = chat.message_set.last()
        return MessageSerializer(message).data if message else None

    def get_unread_admin(self, chat):
        last = chat.message_set.filter(sent_by_admin=False).last()
        return bool(last and last.time > chat.admin_last_seen)

    def get_unread_user(self, chat):
        last = chat.message_set.filter(sent_by_admin=True).last()
        return bool(last and last.time > chat.user_last_seen)
