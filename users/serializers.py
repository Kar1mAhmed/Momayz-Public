from dj_rest_auth.serializers import UserDetailsSerializer
from rest_framework import serializers

from .models import User

PRIVATE_FIELDS = ["is_superuser", "is_staff", "last_login", "date_joined", "is_active"]


class UserRegisterSerializer(UserDetailsSerializer):
    """Sign-up payload. The phone number must have been verified by OTP first."""

    password2 = serializers.CharField(style={"input_type": "password"}, write_only=True)

    class Meta:
        model = User
        exclude = PRIVATE_FIELDS
        extra_kwargs = {"password": {"write_only": True}}

    def validate(self, attrs):
        if attrs.get("password") != attrs.get("password2"):
            raise serializers.ValidationError({"password": "Passwords must match."})
        return attrs

    def save(self, request):
        data = self.validated_data
        user = User(
            username=data["username"],
            name=data["name"],
            gender=data["gender"],
            email=data["email"],
            city=data.get("city"),
            img=data.get("img"),
            notification_token=data.get("notification_token"),
        )
        user.set_password(data["password"])
        user.save()
        return user


class ProfileSerializer(UserDetailsSerializer):
    """The signed-in user's profile."""

    city_name = serializers.CharField(source="city.name", read_only=True)

    class Meta:
        model = User
        exclude = PRIVATE_FIELDS + ["password"]
        read_only_fields = ("id", "username", "credits")
