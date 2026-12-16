from rest_framework import serializers

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    # Strings, because FCM notification data must be string-valued.
    transaction_id = serializers.CharField()
    success = serializers.CharField()
    amount_cents = serializers.CharField()
    created_at = serializers.CharField()

    class Meta:
        model = Payment
        fields = ["transaction_id", "amount_cents", "success", "created_at", "payment_type"]
