from rest_framework import serializers

from .models import Area, Govern


class GovernSerializer(serializers.ModelSerializer):
    class Meta:
        model = Govern
        fields = "__all__"


class AreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Area
        fields = "__all__"
