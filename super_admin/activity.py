"""Record staff sessions and exports alongside Django's existing change history."""

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver
from django.urls import reverse

LOGIN, LOGOUT, EXPORT = "Signed in", "Signed out", "Exported"
EVENTS = {ADDITION: "Created", CHANGE: "Changed", DELETION: "Deleted"}
RESTORE = "Restored from recycle bin"


def record(user, event, description):
    # A non-object entry has no content type and never appears in object history.
    LogEntry.objects.create(
        user=user, action_flag=CHANGE, object_repr=description[:200], change_message=event
    )


@receiver(user_logged_in)
@receiver(user_logged_out)
def track_session(sender, request, user, signal, **kwargs):
    if user and user.is_staff and request and request.path.startswith(reverse("admin:index")):
        record(user, LOGIN if signal is user_logged_in else LOGOUT, "Admin session")
