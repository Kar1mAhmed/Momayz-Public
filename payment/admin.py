from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """Read-only audit log of top-ups."""

    list_display = [
        "transaction_id",
        "user",
        "amount_cents",
        "currency",
        "success",
        "payment_type",
        "created_at",
    ]
    list_filter = ["success", "payment_type"]
    search_fields = ["transaction_id", "order_id", "user__username"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
