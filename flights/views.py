import datetime

from django.db.models import F, Q
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from project.timeutils import local_today

from .models import Flight
from .serializers import FlightSerializer


def available_flights(**filters):
    """Flights that still have at least one free seat."""
    return Flight.objects.filter(taken_seats__lt=F("total_seats"), **filters).select_related(
        "program__move_from", "program__move_to"
    )


def flights_for_user_on(user, date):
    """Flights to or from the user's city on ``date``."""
    city = Q(program__move_from=user.city) | Q(program__move_to=user.city)
    return available_flights(date=date).filter(city)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def today_flights(request):
    flights = flights_for_user_on(request.user, local_today())
    return Response(FlightSerializer(flights, many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tomorrow_flights(request):
    flights = flights_for_user_on(request.user, local_today() + datetime.timedelta(days=1))
    return Response(FlightSerializer(flights, many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def flights_by_date(request):
    """Search: ``?date=YYYY-MM-DD&move_from=<area name>&move_to=<area name>``."""
    date = parse_date(request.query_params.get("date", ""))
    if date is None:
        return Response({"detail": "date must be YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)

    flights = available_flights(
        date=date,
        program__move_from__name=request.query_params.get("move_from"),
        program__move_to__name=request.query_params.get("move_to"),
    )
    return Response(FlightSerializer(flights, many=True).data)
