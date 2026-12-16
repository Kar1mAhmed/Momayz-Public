from django.contrib import admin

from project.timeutils import local_today

from .models import Reservation, Subscription


class RefundingDeleteMixin:
    """
    Replace Django's bulk delete (which skips ``Model.delete``) with one that
    deletes item by item, so seats are freed and users are refunded.
    """

    actions = ["delete_with_refund"]

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    @admin.action(description="Delete selected (free seats and refund)")
    def delete_with_refund(self, request, queryset):
        for item in queryset:
            item.delete()
        self.message_user(request, f"{len(queryset)} item(s) deleted and refunded.")


@admin.register(Reservation)
class ReservationAdmin(RefundingDeleteMixin, admin.ModelAdmin):
    readonly_fields = ["seat_number", "subscription"]
    list_display = ["user_name", "user_phone", "move_from", "move_to", "date", "time", "seat_number"]
    search_fields = ["flight__program__move_from__name", "flight__program__move_to__name", "flight__date"]
    list_filter = ["flight__program__move_from", "flight__program__move_to", "flight__time", "flight__date"]
    autocomplete_fields = ["user"]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(flight__date__gte=local_today())

    @admin.display(description="User name")
    def user_name(self, obj):
        return obj.user.name

    @admin.display(description="User phone")
    def user_phone(self, obj):
        return obj.user.username

    @admin.display(description="From")
    def move_from(self, obj):
        return obj.flight.program.move_from

    @admin.display(description="To")
    def move_to(self, obj):
        return obj.flight.program.move_to

    @admin.display(description="Date")
    def date(self, obj):
        return obj.flight.date

    @admin.display(description="Time")
    def time(self, obj):
        return obj.flight.time


@admin.register(Subscription)
class SubscriptionAdmin(RefundingDeleteMixin, admin.ModelAdmin):
    list_display = ["user", "package", "passed_flights", "total_flights"]

    @admin.display(description="Passed flights")
    def passed_flights(self, obj):
        return obj.passed_flights_count()

    @admin.display(description="Total flights")
    def total_flights(self, obj):
        return obj.total_flights_count()
