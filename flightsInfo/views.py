from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from flights.models import Program

from .models import Package
from .serializers import AppointmentsSerializer, PackageSerializer


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_packages(request):
    """Monthly packages available in the user's city."""
    packages = Package.objects.filter(city=request.user.city)
    return Response(PackageSerializer(packages, many=True).data)


def _appointments(**program_filter):
    program = Program.objects.filter(**program_filter).first()
    if program is None:
        return Response({"detail": "No route found for your city."}, status=status.HTTP_404_NOT_FOUND)
    return Response(AppointmentsSerializer(program.move_at.all(), many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def go_appointments(request):
    """Weekly departure slots from the user's city (outbound trip)."""
    return _appointments(move_from=request.user.city)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def return_appointments(request):
    """Weekly departure slots back to the user's city (return trip)."""
    return _appointments(move_to=request.user.city)
