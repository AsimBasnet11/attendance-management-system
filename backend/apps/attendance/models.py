from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.utils import minutes_between


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        HALF_DAY = "half_day", "Half Day"
        ABSENT = "absent", "Absent"
        ON_LEAVE = "on_leave", "On Leave"
        HOLIDAY = "holiday", "Holiday"

    class Source(models.TextChoices):
        AUTO = "auto", "Self check-in"
        MANUAL = "manual", "Manual entry"
        CORRECTION = "correction", "Approved correction"
        LEAVE = "leave", "Leave"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_records"
    )
    date = models.DateField()
    check_in = models.DateTimeField(null=True, blank=True)
    check_out = models.DateTimeField(null=True, blank=True)
    break_in = models.DateTimeField(null=True, blank=True)
    break_out = models.DateTimeField(null=True, blank=True)
    total_work_minutes = models.PositiveIntegerField(default=0)
    total_break_minutes = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ABSENT
    )
    source = models.CharField(
        max_length=20, choices=Source.choices, default=Source.AUTO
    )
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-check_in"]
        constraints = [
            models.UniqueConstraint(fields=["user", "date"], name="unique_attendance_per_user_day"),
            models.CheckConstraint(
                check=Q(check_out__isnull=True) | Q(check_in__isnull=True) | Q(check_out__gte=models.F("check_in")),
                name="checkout_after_checkin",
            ),
            models.CheckConstraint(
                check=Q(break_out__isnull=True) | Q(break_in__isnull=True) | Q(break_out__gte=models.F("break_in")),
                name="breakout_after_breakin",
            ),
        ]
        indexes = [
            models.Index(fields=["date", "status"]),
            models.Index(fields=["user", "date"]),
        ]
        permissions = [
            ("view_all_attendance", "Can view attendance of all users"),
            ("manage_attendance", "Can manually add or edit any attendance record"),
        ]

    def __str__(self):
        return f"{self.user} - {self.date}"

    @property
    def is_checked_in(self):
        return bool(self.check_in)

    @property
    def is_checked_out(self):
        return bool(self.check_out)

    @property
    def is_on_break(self):
        return bool(self.break_in and not self.break_out)

    def calculate(self):
        """Recompute break/work minutes and status from the stored timestamps."""
        if self.status == self.Status.ON_LEAVE:
            return

        # Keep the accumulated total for legacy rows, but never ignore a
        # manually entered break pair. Using max() avoids double-counting when
        # break_out() has already added the same minutes to the total.
        break_minutes = self.total_break_minutes or 0
        if self.break_in and self.break_out:
            break_minutes = max(
                break_minutes, minutes_between(self.break_in, self.break_out)
            )
        self.total_break_minutes = break_minutes

        if self.check_in and self.check_out:
            span = minutes_between(self.check_in, self.check_out)
            self.total_work_minutes = max(0, span - break_minutes)
            rules = settings.ATTENDANCE
            if self.total_work_minutes >= rules["WORK_DAY_MINUTES"]:
                self.status = self.Status.PRESENT
            elif self.total_work_minutes >= rules["HALF_DAY_MINUTES"]:
                self.status = self.Status.HALF_DAY
            else:
                self.status = self.Status.ABSENT
        elif self.check_in:
            self.total_work_minutes = 0
            self.status = self.Status.PRESENT
        else:
            self.total_work_minutes = 0
            if self.status != self.Status.HOLIDAY:
                self.status = self.Status.ABSENT

    def clean(self):
        if self.check_in and self.check_out and self.check_out < self.check_in:
            raise ValidationError({"check_out": "Check-out cannot be before check-in."})
        if self.break_in and self.break_out and self.break_out < self.break_in:
            raise ValidationError({"break_out": "Break-out cannot be before break-in."})

    def save(self, *args, **kwargs):
        self.calculate()
        update_fields = kwargs.get("update_fields")
        if update_fields:
            kwargs["update_fields"] = set(update_fields) | {
                "total_work_minutes", "total_break_minutes", "status", "updated_at"
            }
        super().save(*args, **kwargs)


class AttendanceCorrection(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_corrections"
    )
    date = models.DateField()
    requested_check_in = models.DateTimeField(null=True, blank=True)
    requested_check_out = models.DateTimeField(null=True, blank=True)
    reason = models.TextField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_corrections",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    attendance = models.ForeignKey(
        Attendance,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="corrections",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "date"],
                condition=Q(status="pending"),
                name="one_pending_correction_per_user_day",
            ),
            models.CheckConstraint(
                check=Q(requested_check_out__isnull=True)
                | Q(requested_check_in__isnull=True)
                | Q(requested_check_out__gte=models.F("requested_check_in")),
                name="correction_checkout_after_checkin",
            ),
        ]
        indexes = [models.Index(fields=["status", "date"])]
        permissions = [
            ("review_correction", "Can approve or reject attendance corrections"),
        ]

    def __str__(self):
        return f"{self.user} correction {self.date} ({self.status})"
