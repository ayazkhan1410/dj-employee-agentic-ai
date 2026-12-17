"""Display helpers shared by the record lists and admin overview."""

from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import Truncator

from .lists import AdminToolsMixin
from .recycle import RecycleMixin


def badge(value, label):
    return format_html('<span class="badge state-{}">{}</span>', value, label)


def identity(user):
    if not user:
        return "—"
    name = user.get_full_name() or user.username
    initials = "".join(word[0] for word in name.split()[:2]).upper()
    secondary = user.email if user.email != name else ""
    return format_html(
        '<span class="identity"><span aria-hidden="true" class="avatar tone-{}">{}</span>'
        "<span>{}<small>{}</small></span></span>",
        user.pk % 5,
        initials,
        name,
        secondary,
    )


def preview(value, length=95):
    if not value:
        return "—"
    return format_html('<span class="preview">{}</span>', Truncator(value).chars(length))


def local_date(value):
    return timezone.localtime(value).strftime("%b %d, %Y")


def money(amount):
    return format_html('<span class="money">${}</span>', f"{amount:,.2f}")


class RecordAdmin(RecycleMixin, AdminToolsMixin, admin.ModelAdmin):
    list_per_page = 20
    ordering = ("-created_at",)
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Created", ordering="created_at")
    def created(self, obj):
        return local_date(obj.created_at)

    @admin.display(description="Customer", ordering="user__username")
    def customer(self, obj):
        return identity(obj.user)

    @admin.display(description="Order", ordering="order_id")
    def order_number(self, obj):
        return f"#{obj.order_id}" if obj.order_id else "—"

    @admin.display(description="Status", ordering="status")
    def status_label(self, obj):
        return badge(obj.status, obj.get_status_display())
