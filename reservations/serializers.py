from rest_framework import serializers

from .models import Reservation, Subscription


class ReservationSerializer(serializers.ModelSerializer):
    move_from = serializers.CharField(source="flight.program.move_from")
    move_to = serializers.CharField(source="flight.program.move_to")
    date = serializers.CharField(source="flight.date")
    time = serializers.CharField(source="flight.time")
    price = serializers.CharField(source="flight.program.price")
    arrive_at = serializers.TimeField(source="flight.arrive_at", read_only=True)

    class Meta:
        model = Reservation
        exclude = ["reserved_at", "user", "flight"]


class SubscriptionSerializer(serializers.ModelSerializer):
    package_name = serializers.CharField(source="package.name")
    total_reservations = serializers.CharField(source="package.num_of_flights")
    price = serializers.CharField(source="package.price")
    passed_reservations = serializers.IntegerField(source="passed_flights_count", read_only=True)

    class Meta:
        model = Subscription
        exclude = ["package", "user", "id", "reservations"]
