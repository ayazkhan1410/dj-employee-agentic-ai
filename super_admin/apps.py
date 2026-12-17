from django.apps import AppConfig


class SuperAdminConfig(AppConfig):
    name = "super_admin"
    verbose_name = "Super Admin"

    def ready(self):
        from . import activity  # noqa: F401
