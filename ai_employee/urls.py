from baton.autodiscover import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("baton/", include("baton.urls")),
    path("api/auth/", include("accounts.urls")),
    path(
        "api/token/refresh/", TokenRefreshView.as_view(),
        name="token_refresh"
    ),
    path("api/orders/", include("orders.urls")),
    path("api/support/", include("support.urls")),
]
