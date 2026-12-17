from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as DjangoGroupAdmin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group, User
from django.urls import reverse
from django.utils.html import format_html

from super_admin.display import badge, identity, local_date
from super_admin.lists import AdminToolsMixin

admin.site.unregister([User, Group])


class AccountTools(AdminToolsMixin):
    def has_delete_permission(self, request, obj=None):
        # Account deletion could permanently cascade through the entire customer history.
        return False


@admin.register(Group)
class GroupAdmin(AccountTools, DjangoGroupAdmin):
    range_field = None
    list_display = ("name", "id")


@admin.register(User)
class UserAdmin(AccountTools, DjangoUserAdmin):
    range_field = "date_joined"
    list_display = ("id", "person", "username", "access", "state", "joined", "profile_link")
    list_display_links = ("id", "person")
    list_per_page = 20

    @admin.display(description="Customer 360°")
    def profile_link(self, obj):
        return format_html(
            '<a href="{}">View profile</a>', reverse("super_admin:customer", args=[obj.pk])
        )

    @admin.display(description="User", ordering="first_name")
    def person(self, obj):
        return identity(obj)

    @admin.display(description="Access", ordering="is_staff")
    def access(self, obj):
        if obj.is_superuser:
            return "Super admin"
        return "Staff" if obj.is_staff else "Customer"

    @admin.display(description="Status", ordering="is_active")
    def state(self, obj):
        return badge("active", "Active") if obj.is_active else badge("inactive", "Inactive")

    @admin.display(description="Joined", ordering="date_joined")
    def joined(self, obj):
        return local_date(obj.date_joined)

    ordering = ("id",)
    search_fields = ("id", "username", "email", "first_name", "last_name")
    list_filter = ("is_staff", "is_superuser", "is_active", "groups")
    readonly_fields = ("id", "last_login", "date_joined")

    fieldsets = (
        (None, {"fields": ("id", "username", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name", "email")}),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
