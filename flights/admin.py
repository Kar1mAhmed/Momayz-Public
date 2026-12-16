from django.contrib import admin

from project.timeutils import local_today

from .models import Flight, Program


@admin.register(Flight)
class FlightAdmin(admin.ModelAdmin):
    """Upcoming flights only; past ones are cleaned up by the nightly job."""

    list_display = ["move_from", "move_to", "date", "time", "taken_seats", "total_seats"]
    list_filter = ["program__move_from", "program__move_to", "time", "date", "program__price"]
    search_fields = ["program__move_from__name", "program__move_to__name", "date", "time"]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(date__gte=local_today())

    @admin.display(description="From")
    def move_from(self, obj):
        return obj.program.move_from

    @admin.display(description="To")
    def move_to(self, obj):
        return obj.program.move_to


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ["move_from", "move_to", "bus", "duration", "price", "auto_create"]
