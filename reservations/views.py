import datetime

from django.db.models import Sum
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from flights.models import Flight, FlightFull
from flights.serializers import FlightSerializer
from flightsInfo.models import Package
from project.timeutils import local_today
from users.models import InsufficientCredits

from .models import Reservation, Subscription, SubscriptionFailed
from .serializers import ReservationSerializer, SubscriptionSerializer
from .services import FLIGHTS_PER_DAY, WEEKS_PER_PACKAGE, package_flights

# User-facing messages (the app is in Arabic).
MSG_FLIGHT_NOT_FOUND = "لم يتم العثور علي الرحلة."
MSG_NO_CREDITS = "لا يتوفر رصيد كافي لحجز الرحلة."
MSG_FLIGHT_FULL = "الرحلة ممتلئة."
MSG_BOOKED = "تم حجز الرحلة بنجاح."
MSG_RESERVATION_NOT_FOUND = "لم يتم العثور علي الحجز."
MSG_DEPARTS_TODAY = "لا يمكن تعديل الرحلة, موعد الأنطلاق اليوم."
MSG_EDITED = "تم تعديل موعد الرحلة بنجاح."
MSG_EDIT_FAILED = "فشل التعديل برجاء المحاولة مرة أخرى."


class ReservationView(APIView):
    """List your upcoming reservations, or book a single trip."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        reservations = Reservation.objects.filter(
            user=request.user, flight__date__gte=local_today()
        ).select_related("flight__program__move_from", "flight__program__move_to")
        return Response(ReservationSerializer(reservations, many=True).data)

    def post(self, request):
        flight = Flight.objects.filter(pk=request.data.get("flight_id")).first()
        if flight is None:
            return Response({"detail": MSG_FLIGHT_NOT_FOUND}, status=status.HTTP_404_NOT_FOUND)

        try:
            reservation = Reservation.objects.create(user=request.user, flight=flight)
        except InsufficientCredits:
            return Response({"detail": MSG_NO_CREDITS}, status=status.HTTP_400_BAD_REQUEST)
        except FlightFull:
            return Response({"detail": MSG_FLIGHT_FULL}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {"detail": MSG_BOOKED, "reservation_info": ReservationSerializer(reservation).data},
            status=status.HTTP_201_CREATED,
        )


class PackageView(APIView):
    """Your current monthly package, or buy one."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        subscription = Subscription.objects.filter(user=request.user).first()
        if subscription is None:
            return Response(self.pay_as_you_go_summary(request.user))
        return Response(SubscriptionSerializer(subscription).data)

    def post(self, request):
        package = Package.objects.filter(pk=request.data.get("package_id")).first()
        if package is None:
            return Response({"detail": "Package doesn't exist."}, status=status.HTTP_404_NOT_FOUND)

        if request.user.credits < package.price:
            return Response({"detail": "Not enough credits."}, status=status.HTTP_400_BAD_REQUEST)

        days = request.data.get("days") or []
        days_per_week = package.num_of_flights // (WEEKS_PER_PACKAGE * FLIGHTS_PER_DAY)
        if len(days) != days_per_week:
            return Response(
                {"detail": f"This package is {days_per_week} days per week."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        flights = package_flights(request.user, days)
        if not flights or len(flights) != package.num_of_flights:
            return Response(
                {"detail": "Some of the chosen trips aren't scheduled. Please try again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            Subscription.objects.subscribe(user=request.user, package=package, flights=flights)
        except SubscriptionFailed as error:
            body = {"detail": str(error)}
            if error.flight is not None:
                body["error_at_flight"] = FlightSerializer(error.flight).data
            return Response(body, status=status.HTTP_400_BAD_REQUEST)

        return Response({"detail": "Package reserved successfully."}, status=status.HTTP_201_CREATED)

    @staticmethod
    def pay_as_you_go_summary(user):
        """The same shape as a subscription, summarising the last 30 days of single trips."""
        since = local_today() - datetime.timedelta(days=30)
        recent = Reservation.objects.filter(user=user, flight__date__gte=since).order_by("-flight__date")
        latest = recent.first()
        return {
            "package_name": "اشتراك يومي",  # "pay as you go"
            "total_reservations": recent.count(),
            "price": recent.aggregate(total=Sum("flight__program__price"))["total"] or 0,
            "passed_reservations": 0,
            "first_flight_date": "",
            "last_flight_date": latest.flight.date if latest else "",
        }


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def edit_reservation(request):
    """Move one of your reservations to another flight on the same route."""
    reservation = Reservation.objects.filter(
        pk=request.data.get("reservation_to_cancel"), user=request.user
    ).first()
    if reservation is None:
        return Response({"detail": MSG_RESERVATION_NOT_FOUND}, status=status.HTTP_404_NOT_FOUND)

    if reservation.flight.date == local_today():
        return Response({"detail": MSG_DEPARTS_TODAY}, status=status.HTTP_400_BAD_REQUEST)

    try:
        reservation.replace(request.data.get("flight_to_reserve"))
    except (Flight.DoesNotExist, ValueError):
        return Response({"detail": MSG_EDIT_FAILED}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {"detail": MSG_EDITED, "reservation": ReservationSerializer(reservation).data},
        status=status.HTTP_200_OK,
    )
