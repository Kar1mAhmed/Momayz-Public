from decimal import Decimal

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import User

from .models import Payment
from .serializers import PaymentSerializer
from .services import is_authentic


class PaymentView(APIView):
    """
    Paymob's server-to-server callback after a top-up.

    The request is only trusted after its HMAC signature checks out. A
    successful transaction adds the amount to the user's credits and sends
    them a push notification.
    """

    authentication_classes = []  # Paymob authenticates with the HMAC signature.
    permission_classes = []

    def get(self, request):
        return Response(status=status.HTTP_200_OK)

    def post(self, request):
        transaction = request.data.get("obj")
        if not isinstance(transaction, dict) or not is_authentic(
            transaction, request.query_params.get("hmac")
        ):
            return Response(status=status.HTTP_401_UNAUTHORIZED)

        phone = transaction["payment_key_claims"]["billing_data"]["phone_number"]
        user = User.objects.filter(username=phone).first()
        if user is None:
            return Response({"detail": "Unknown user."}, status=status.HTTP_404_NOT_FOUND)

        # Paymob retries callbacks; record each transaction only once.
        if Payment.objects.filter(transaction_id=transaction["id"]).exists():
            return Response({"detail": "Already processed."}, status=status.HTTP_200_OK)

        payment = PaymentSerializer(self.record(transaction, user)).data

        if transaction["success"]:
            amount = Decimal(transaction["amount_cents"]) / 100
            user.add_credits(amount)
            user.send_notification(f"تم إضافة {amount} جنية لحسابكم.", data=payment)
            return Response(payment, status=status.HTTP_200_OK)

        user.send_notification("حدث خطأ أثناء شحن الرصيد.", data=payment)
        return Response(payment, status=status.HTTP_400_BAD_REQUEST)

    @staticmethod
    def record(transaction, user):
        return Payment.objects.create(
            user=user,
            transaction_id=transaction["id"],
            order_id=transaction["order"]["id"],
            amount_cents=transaction["amount_cents"],
            currency=transaction["currency"],
            pending=transaction["pending"],
            success=transaction["success"],
            created_at=transaction["created_at"],
            payment_type=transaction["source_data"]["type"],
        )
