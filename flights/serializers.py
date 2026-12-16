from rest_framework import serializers

from .models import Flight

# Name of the shared destination. Trips to it are outbound, trips from it are returns.
UNIVERSITY = "الجامعة"


class FlightSerializer(serializers.ModelSerializer):
    move_from = serializers.CharField(source="program.move_from")
    move_to = serializers.CharField(source="program.move_to")
    price = serializers.CharField(source="program.price")
    flight_type = serializers.SerializerMethodField()
    arrive_at = serializers.TimeField(read_only=True)

    class Meta:
        model = Flight
        fields = [
            "id",
            "date",
            "time",
            "taken_seats",
            "total_seats",
            "move_from",
            "move_to",
            "price",
            "flight_type",
            "arrive_at",
        ]

    def get_flight_type(self, obj):
        return "ذهاب" if obj.program.move_to.name == UNIVERSITY else "عودة"  # outbound / return
