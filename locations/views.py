from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Area, Govern
from .serializers import AreaSerializer, GovernSerializer


@api_view(["GET"])
def governs(request):
    """All governorates (public, used by the sign-up form)."""
    return Response(GovernSerializer(Govern.objects.all(), many=True).data)


@api_view(["GET"])
def cities(request):
    """Home towns in a governorate: ``?govern_id=<id>`` (defaults to 1)."""
    govern_id = request.query_params.get("govern_id", 1)
    areas = Area.objects.filter(govern=govern_id, city=True)
    return Response(AreaSerializer(areas, many=True).data)
