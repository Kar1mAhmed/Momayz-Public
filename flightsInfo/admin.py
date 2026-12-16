from django.contrib import admin

from .models import Appointments, Bus, Package


@admin.register(Bus)
class BusAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "seats"]


@admin.register(Appointments)
class AppointmentsAdmin(admin.ModelAdmin):
    list_display = ["id", "day", "time"]


@admin.register(Package)
class PackageAdmin(admin.ModelAdmin):
    list_display = ["city", "name", "num_of_flights", "price"]
