from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.utils import daterange


class LeaveBalance(models.Model):
    """Monthly entitlement and manual adjustments for one user.

    Usage is derived from approved leave requests, so the balance can never
    drift out of sync with the leave ledger.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="leave_balances"
    )
    year = models.PositiveIntegerField()
    month = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    full_entitlement = models.PositiveSmallIntegerField(default=1)
    half_entitlement = models.PositiveSmallIntegerField(default=1)
    adjustment_full_days = models.IntegerField(default=0)
    adjustment_half_days = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-year", "-month", "user__first_name"]
        constraints = [
            models.UniqueConstraint(fields=["user", "year", "month"], name="unique_balance_per_user_month"),
        ]
        permissions = [
            ("manage_leave_balance", "Can adjust leave balances and entitlements"),
        ]

    def __str__(self):
        return f"{self.user} {self.year}-{self.month:02d}"

    @property
    def full_available(self):
        return self.full_entitlement + self.adjustment_full_days - self.full_days_used

    @property
    def half_available(self):
        return self.half_entitlement + self.adjustment_half_days - self.half_days_used

    # Populated by the serializer to avoid duplicate queries.
    full_days_used = 0
    half_days_used = 0


class LeaveRequest(models.Model):
    class Type(models.TextChoices):
        FULL_DAY = "full_day", "Full Day"
        HALF_DAY = "half_day", "Half Day"
        EXTRA = "extra", "Additional / Long Leave"

    class HalfDayPeriod(models.TextChoices):
        FIRST = "first_half", "First Half"
        SECOND = "second_half", "Second Half"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="leave_requests"
    )
    leave_type = models.CharField(max_length=20, choices=Type.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    half_day_period = models.CharField(
        max_length=20, choices=HalfDayPeriod.choices, blank=True
    )
    days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    reason = models.TextField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_leaves",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_date", "-created_at"]
        constraints = [
            models.CheckConstraint(check=Q(end_date__gte=models.F("start_date")), name="leave_end_after_start"),
        ]
        indexes = [
            models.Index(fields=["status", "start_date"]),
            models.Index(fields=["user", "status"]),
        ]
        permissions = [
            ("view_all_leave", "Can view leave requests and balances of all users"),
            ("approve_leave", "Can approve or reject leave requests"),
        ]

    def __str__(self):
        return f"{self.user} {self.leave_type} {self.start_date}"

    def calculate_days(self):
        if self.leave_type == self.Type.HALF_DAY:
            return Decimal("0.5")
        span = (self.end_date - self.start_date).days + 1
        return Decimal(max(span, 0))

    def save(self, *args, **kwargs):
        self.days = self.calculate_days()
        super().save(*args, **kwargs)

    def dates(self):
        return list(daterange(self.start_date, self.end_date))


def month_bounds(year, month):
    start = date(year, month, 1)
    end = date(year, month, monthrange(year, month)[1])
    return start, end


def next_month(year, month):
    return (year + 1, 1) if month == 12 else (year, month + 1)
