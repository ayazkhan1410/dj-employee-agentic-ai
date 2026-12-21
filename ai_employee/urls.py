from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from accounts.views import RefreshView
from ai_employee.health import DatabaseHealthView
from support.views import AgentLogStreamAPIView

urlpatterns = [
    path("health/", DatabaseHealthView.as_view(), name="health_check"),
    path("admin/", include("super_admin.urls")),
    path("admin/", admin.site.urls),

    path("api/auth/", include("accounts.urls")),
    path(
        "api/token/refresh/", RefreshView.as_view(),
        name="token_refresh"
    ),
    path("api/orders/", include("orders.urls")),
    path("api/support/", include("support.urls")),

    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),

    path("api/events/test/", AgentLogStreamAPIView.as_view(), {"test_stream": True}),
    path("api/events/", AgentLogStreamAPIView.as_view(), name="activity-stream"),
]

if settings.ENABLE_SILK:
    urlpatterns.append(path("silk/", include("silk.urls", namespace="silk")))
