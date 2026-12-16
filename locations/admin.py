from django.contrib import admin

from .models import Area, Govern


@admin.register(Govern)
class GovernAdmin(admin.ModelAdmin):
    list_display = ["id", "name"]


@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "govern", "city"]
    list_filter = ["govern", "city"]
