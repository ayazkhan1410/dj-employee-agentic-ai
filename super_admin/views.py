from collections import defaultdict

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.views.decorators.http import require_POST

from ai_employee.pagination import paginate_admin
from orders.models import Order, RefundRequest
from orders.utils.choices import OrderStatus
from support.models import Conversation

from .activity import EVENTS, EXPORT, LOGIN, LOGOUT, RESTORE
from .models import RecycleBatch, SavedFilter, Visit
from .recycle import RECYCLABLE, restore


def page(request, template, title, **data):
    request.current_app = admin.site.name
    return TemplateResponse(
        request,
        f"admin/{template}.html",
        {**admin.site.each_context(request), "title": title, **data},
    )


def accessible(request):
    return {
        model._meta.label_lower: model_admin
        for model in [*RECYCLABLE, User, Group]
        if (model_admin := admin.site.get_model_admin(model)).has_view_or_change_permission(request)
    }


def admin_url(label, pk=None):
    base = "admin:" + label.replace(".", "_")
    return reverse(base + "_change", args=[pk]) if pk else reverse(base + "_changelist")


def workspace(request):
    allowed = accessible(request)
    filters = SavedFilter.objects.filter(user=request.user, model_label__in=allowed)
    for item in filters:
        item.url = admin_url(item.model_label) + "?" + item.query
        item.collection = allowed[item.model_label].opts.verbose_name_plural

    visits = Visit.objects.filter(user=request.user, model_label__in=allowed)
    pins = paginate_admin(request, visits.filter(bookmarked=True), 20)
    recent = list(visits[:20])
    grouped = defaultdict(list)
    for visit in [*pins, *recent]:
        grouped[visit.model_label].append(visit)
    for label, items in grouped.items():
        model_admin = allowed[label]
        records = model_admin.get_queryset(request).in_bulk([v.object_id for v in items])
        for item in items:
            obj = records.get(item.object_id)
            if obj and model_admin.has_view_or_change_permission(request, obj):
                item.url = admin_url(label, item.object_id)
                item.title = str(obj)
                item.kind = model_admin.opts.verbose_name
    return page(
        request,
        "workspace",
        "My workspace",
        filters=filters,
        pins=pins,
        recent=[v for v in recent if hasattr(v, "url")],
    )


@require_POST
def remove_filter(request, pk):
    get_object_or_404(SavedFilter, user=request.user, pk=pk).delete()
    return redirect("super_admin:workspace")


@require_POST
def bookmark(request, pk):
    visit = get_object_or_404(Visit, user=request.user, pk=pk)
    if "workspace" in request.POST and request.POST.get("pin") == "0":
        Visit.objects.filter(pk=visit.pk).update(bookmarked=False)
        return redirect("super_admin:workspace")
    model_admin = accessible(request).get(visit.model_label)
    if not model_admin:
        raise PermissionDenied
    obj = get_object_or_404(model_admin.get_queryset(request), pk=visit.object_id)
    if not model_admin.has_view_or_change_permission(request, obj):
        raise PermissionDenied
    visit.bookmarked = request.POST.get("pin") == "1"
    visit.save(update_fields=["bookmarked"])
    return redirect(admin_url(visit.model_label, visit.object_id))


def customer(request, pk):
    allowed = accessible(request)
    if "auth.user" not in allowed:
        raise PermissionDenied
    user = get_object_or_404(allowed["auth.user"].get_queryset(request), pk=pk)
    data = {}
    for model, key, lookup in (
        (Order, "orders", "user"),
        (RefundRequest, "refunds", "order__user"),
        (Conversation, "chats", "user"),
    ):
        model_admin = allowed.get(model._meta.label_lower)
        if model_admin:
            qs = (
                model_admin.get_queryset(request)
                .filter(**{lookup: user})
                .order_by("-created_at", "-pk")
            )
            data[key] = paginate_admin(request, qs, 8, page_param=key)
            if model is Order:
                data["value"] = (
                    qs.exclude(status=OrderStatus.CANCELLED).aggregate(total=Sum("total_amount"))[
                        "total"
                    ]
                    or 0
                )
    return page(request, "customer", "Customer 360°", customer=user, **data)


def recycle(request):
    allowed = {
        label: ma
        for label, ma in accessible(request).items()
        if ma.model in RECYCLABLE and ma.has_delete_permission(request)
    }
    batches = RecycleBatch.objects.filter(model_label__in=allowed).select_related("deleted_by")
    results = paginate_admin(request, batches, 25)
    for batch in results:
        batch.kind = allowed[batch.model_label].opts.verbose_name
        batch.can_restore = allowed[batch.model_label].has_change_permission(request)
    return page(request, "recycle", "Recycle bin", results=results)


@require_POST
@transaction.atomic
def restore_batch(request, pk):
    batch = get_object_or_404(RecycleBatch.objects.select_for_update(), pk=pk)
    if batch.model_label not in accessible(request):
        raise PermissionDenied
    try:
        restore(request, batch)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        messages.success(request, f"Restored {batch.title} and its related records.")
    return redirect("super_admin:recycle")


def activity(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    events = LogEntry.objects.select_related("user", "content_type").order_by("-action_time", "-pk")
    query = request.GET.get("q", "").strip()
    if query:
        events = events.filter(Q(user__username__icontains=query) | Q(object_repr__icontains=query))
    kind = request.GET.get("kind")
    if kind == "session":
        events = events.filter(content_type=None, change_message__in=[LOGIN, LOGOUT])
    elif kind == "export":
        events = events.filter(content_type=None, change_message=EXPORT)
    elif kind == "edit":
        events = events.filter(content_type__isnull=False)
    results = paginate_admin(request, events, 30)
    for event in results:
        if event.change_message in (LOGIN, LOGOUT, EXPORT, RESTORE):
            event.label = event.change_message
        else:
            event.label = EVENTS.get(event.action_flag, "Activity")
            event.detail = event.get_change_message()
    return page(request, "activity", "Admin activity", results=results, query=query, kind=kind)


def chroma(request):
    if not request.user.is_superuser:
        raise PermissionDenied

    import chromadb
    from chromadb.errors import NotFoundError

    path = settings.BASE_DIR / "chroma_db"
    name = "brightcart_docs"
    context = {"collection_name": name}
    if (path / "chroma.sqlite3").is_file():
        client = chromadb.PersistentClient(path=str(path))
        try:
            collection = client.get_collection(name)
        except NotFoundError:
            pass
        else:
            results = paginate_admin(request, range(collection.count()), 20)
            context["results"] = results
            if results:
                data = collection.get(
                    offset=results.start_index() - 1,
                    limit=len(results),
                    include=["documents", "metadatas", "embeddings"],
                )
                context["rows"] = zip(
                    data["ids"], data["documents"], data["metadatas"], data["embeddings"]
                )
    return page(request, "chroma", "ChromaDB", **context)
