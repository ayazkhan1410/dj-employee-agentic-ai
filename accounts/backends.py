"""Django and Axes share one authentication flow for staff and JWT users."""

from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User
from django.http import HttpResponse, JsonResponse


class BrightcartBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, *, by_email=False, **kwargs):
        if not by_email:
            return super().authenticate(request, username=username, password=password, **kwargs)
        # Some seeded accounts use a username that differs from the email.
        try:
            user = User.objects.get(email__iexact=username)
        except (User.DoesNotExist, User.MultipleObjectsReturned):
            # Match the password hashing cost of ModelBackend's missing-user path.
            User().set_password(password)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None


def lockout_response(request, original_response, credentials):
    detail = "Too many failed login attempts. Try again in 15 minutes."
    if request.resolver_match and request.resolver_match.view_name == "login":
        return JsonResponse({"detail": detail}, status=429)
    return HttpResponse(detail, status=429, content_type="text/plain")
