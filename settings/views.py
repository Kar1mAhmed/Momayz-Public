from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import QA
from .serializers import QASerializer


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def faq(request):
    return Response(QASerializer(QA.objects.all(), many=True).data)
