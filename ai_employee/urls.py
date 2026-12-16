from baton.autodiscover import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from accounts.views import RefreshView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("baton/", include("baton.urls")),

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
]
