from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from .models import Chat
from .serializers import ChatSerializer, MessageSerializer


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_chat(request):
    """Message history of the signed-in user's support chat."""
    chat, _ = Chat.objects.get_or_create(user=request.user)
    return Response(MessageSerializer(chat.message_set.all(), many=True).data)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def chat_list(request):
    """Support dashboard: every conversation that has at least one message."""
    chats = Chat.objects.filter(message__isnull=False).distinct().select_related("user")
    return Response(ChatSerializer(chats, many=True).data)
