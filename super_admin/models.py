"""Private workspace preferences and reversible deletion batches."""

import uuid
from typing import ClassVar

from django.conf import settings
from django.db import models


class PersonalRecord(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    model_label = models.CharField(max_length=100)

    class Meta:
        abstract = True


class TablePreference(PersonalRecord):
    hidden = models.JSONField(default=list)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=["user", "model_label"], name="personal_columns"),
        )


class SavedFilter(PersonalRecord):
    name = models.CharField(max_length=80)
    query = models.TextField()

    class Meta:
        ordering: ClassVar = ["name"]
        constraints = (
            models.UniqueConstraint(fields=["user", "model_label", "name"], name="personal_filter"),
        )


class Visit(PersonalRecord):
    object_id = models.PositiveBigIntegerField()
    bookmarked = models.BooleanField(default=False)
    viewed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar = ["-viewed_at"]
        constraints = (
            models.UniqueConstraint(
                fields=["user", "model_label", "object_id"], name="personal_visit"
            ),
        )


class RecycleBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    model_label = models.CharField(max_length=100)
    object_id = models.PositiveBigIntegerField()
    title = models.CharField(max_length=255)
    deleted_at = models.DateTimeField(auto_now_add=True)
    deleted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    record_count = models.PositiveIntegerField(default=1)

    class Meta:
        ordering: ClassVar = ["-deleted_at"]
