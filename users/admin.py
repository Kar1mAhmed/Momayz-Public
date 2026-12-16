from django.contrib import admin

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["username", "name", "city", "govern", "credits"]
    search_fields = ["username", "name"]
    list_filter = ["city", "city__govern"]
    exclude = ["password", "img", "notification_token", "is_active"]

    @admin.display(description="Govern")
    def govern(self, obj):
        return obj.city.govern if obj.city else None
