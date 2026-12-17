"""Reversible admin deletes. The application's normal managers hide archived rows."""

from collections import Counter

from django.contrib import admin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction

from orders.models import Category, Order, OrderItem, Product, RefundRequest
from support.models import AgentLog, Conversation, Message

from .activity import RESTORE
from .models import RecycleBatch

RECYCLABLE = (Category, Product, Order, OrderItem, RefundRequest, Conversation, Message, AgentLog)


def cascade(model, ids, *, lock=False):
    """Walk active descendants only. A previously archived child keeps its own batch."""
    rows = model.objects.filter(pk__in=ids).order_by("pk")
    if lock:
        rows = rows.select_for_update()
    keys = list(rows.values_list("pk", flat=True))
    if not keys:
        return
    yield model, keys
    for relation in model._meta.related_objects:
        if relation.on_delete is not models.CASCADE:
            continue
        child = relation.related_model
        if child not in RECYCLABLE:
            raise PermissionDenied
        children = child.objects.filter(**{f"{relation.field.attname}__in": keys})
        yield from cascade(child, children, lock=lock)


def set_archive(rows, batch_id):
    if rows.model is not Order:
        return rows.update(archive_id=batch_id)
    # Queryset.update skips history signals. Each batch has a single order root.
    order = rows.get()
    order.archive_id = batch_id
    order._change_reason = "Moved to recycle bin" if batch_id else RESTORE
    order.save(update_fields=["archive_id", "updated_at"])
    return 1


class RecycleMixin:
    delete_confirmation_template = "admin/recycle_confirm.html"
    delete_selected_confirmation_template = delete_confirmation_template

    def get_deleted_objects(self, objs, request):
        counts = Counter()
        missing = set()
        for model, keys in cascade(self.model, [obj.pk for obj in objs]):
            counts[model._meta.verbose_name_plural] += len(keys)
            if not self.admin_site.get_model_admin(model).has_delete_permission(request):
                missing.add(model._meta.verbose_name)
        return [], counts, missing, []

    @transaction.atomic
    def delete_model(self, request, obj):
        batch = RecycleBatch(
            model_label=self.opts.label_lower,
            object_id=obj.pk,
            title=str(obj)[:255],
            deleted_by=request.user,
            record_count=0,
        )
        for model, keys in cascade(self.model, [obj.pk], lock=True):
            if not self.admin_site.get_model_admin(model).has_delete_permission(request):
                raise PermissionDenied
            batch.record_count += set_archive(model.objects.filter(pk__in=keys), batch.pk)
        if batch.record_count:
            batch.save()

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        for obj in queryset:
            self.delete_model(request, obj)

    def get_actions(self, request, **kwargs):
        actions = super().get_actions(request, **kwargs)
        if "delete_selected" in actions:
            func, name, _ = actions["delete_selected"]
            actions[name] = (func, name, "Move selected records to recycle bin")
        return actions


@transaction.atomic
def restore(request, batch):
    """Recheck permissions and dependencies before making any record visible."""
    root = None
    for model in RECYCLABLE:
        archived = model.all_objects.filter(archive_id=batch.pk)
        keys = list(archived.select_for_update().values_list("pk", flat=True))
        if not keys:
            continue
        model_admin = admin.site.get_model_admin(model)
        if not model_admin.has_change_permission(request) or not model_admin.has_delete_permission(
            request
        ):
            raise PermissionDenied
        for field in model._meta.fields:
            if field.related_model in RECYCLABLE:
                parents = field.related_model.all_objects.filter(archive_id__isnull=False).exclude(
                    archive_id=batch.pk
                )
                if archived.filter(**{f"{field.name}__in": parents}).exists():
                    raise ValidationError(f"Restore the related {field.verbose_name} first.")
        if model._meta.label_lower == batch.model_label:
            root = archived.get(pk=batch.object_id)
        set_archive(archived, None)
    if root is None:
        raise ValidationError("This record is no longer in the recycle bin.")
    admin.site.get_model_admin(type(root)).log_change(request, root, RESTORE)
    batch.delete()
