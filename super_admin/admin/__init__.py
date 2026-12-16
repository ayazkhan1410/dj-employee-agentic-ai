"""Django discovers this package and loads each set of model registrations."""

from django.contrib import admin

from . import accounts, orders, support

__all__ = ["accounts", "orders", "support"]

admin.site.site_header = "Brightcart"
admin.site.site_title = "Brightcart Admin"
admin.site.index_title = "Overview"
admin.site.enable_nav_sidebar = False
