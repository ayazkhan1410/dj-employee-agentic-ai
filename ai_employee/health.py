from django.conf import settings
from django.http import HttpResponseForbidden
from django.utils.crypto import constant_time_compare
from health_check.views import HealthCheckView


class DatabaseHealthView(HealthCheckView):
    checks = ("health_check.Database",)

    async def get(self, request, *args, **kwargs):
        token = settings.HEALTH_CHECK_AUTH_TOKEN
        if token and not constant_time_compare(
            request.headers.get("Authorization", ""), f"Bearer {token}"
        ):
            return HttpResponseForbidden()
        return await super().get(request, *args, **kwargs)
