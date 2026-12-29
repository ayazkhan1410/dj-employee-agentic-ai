from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords

from orders.utils.choices import Carrier, OrderStatus, RefundStatus


class ActiveManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(archive_id__isnull=True)


class TimeStampedModel(models.Model):
    # A shared UUID identifies exactly which related rows belong to one restore.
    archive_id = models.UUIDField(null=True, editable=False, db_index=True)
    objects = ActiveManager()
    all_objects = models.Manager()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Category(TimeStampedModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Product(TimeStampedModel):
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name="products",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    in_stock = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Order(TimeStampedModel):
    history = HistoricalRecords()
    user = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name="orders"
    )
    carrier = models.CharField(
        max_length=255, choices=Carrier.choices, null=True, blank=True
    )
    tracking_number = models.CharField(max_length=255, null=True, blank=True)
    shipping_address = models.CharField(max_length=255, null=True, blank=True)
    customer_phone = models.CharField(max_length=255, null=True, blank=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=255, choices=OrderStatus.choices,
        default=OrderStatus.PENDING
    )
    delivered_at = models.DateTimeField(null=True, blank=True)

    def set_delivered_at(self):
        # Set once: customers can edit status, so a reset would restart the refund window.
        if self.status == OrderStatus.DELIVERED and self.delivered_at is None:
            self.delivered_at = timezone.now()

    def save(self, *args, **kwargs):
        self.set_delivered_at()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Order #{self.pk}"


class OrderItem(TimeStampedModel):
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="order_items"
    )
    quantity = models.IntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"Item #{self.pk} · Order #{self.order_id}"


class RefundRequest(TimeStampedModel):
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="refund_requests"
    )
    reason = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=255, choices=RefundStatus.choices,
        default=RefundStatus.PENDING
    )

    def __str__(self):
        return f"Refund #{self.pk} · Order #{self.order_id}"
