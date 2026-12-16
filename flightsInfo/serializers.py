from rest_framework import serializers

from .models import Appointments, Package


class PackageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Package
        exclude = ["city"]


class AppointmentsSerializer(serializers.ModelSerializer):
    day_name = serializers.CharField(source="day.name")

    class Meta:
        model = Appointments
        fields = ["time", "day_name"]
