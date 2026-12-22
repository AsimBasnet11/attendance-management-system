from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.attendance.models import Attendance
from apps.core.db import retry_on_db_lock
from apps.core.utils import daterange

from .models import LeaveBalance, LeaveRequest, month_bounds


@retry_on_db_lock
def ensure_balances_for_month(year, month):
    """Bulk-create missing balances for all active users (one INSERT)."""
    from apps.accounts.models import User

    existing = set(
        LeaveBalance.objects.filter(year=year, month=month).values_list("user_id", flat=True)
    )
    missing_ids = list(
        User.objects.filter(is_active=True).exclude(id__in=existing).values_list("id", flat=True)
    )
    if missing_ids:
        LeaveBalance.objects.bulk_create(
            [
                LeaveBalance(
                    user_id=user_id,
                    year=year,
                    month=month,
                    full_entitlement=settings.ATTENDANCE["MONTHLY_FULL_LEAVE"],
                    half_entitlement=settings.ATTENDANCE["MONTHLY_HALF_LEAVE"],
                )
                for user_id in missing_ids
            ],
            ignore_conflicts=True,
        )


@retry_on_db_lock
def ensure_balance(user, year, month):
    balance, _ = LeaveBalance.objects.get_or_create(
        user=user,
        year=year,
        month=month,
        defaults={
            "full_entitlement": settings.ATTENDANCE["MONTHLY_FULL_LEAVE"],
            "half_entitlement": settings.ATTENDANCE["MONTHLY_HALF_LEAVE"],
        },
    )
    return balance


def month_usage(user, year, month, requests=None):
    """Approved full-day and half-day units consumed in a month.

    Pass prefetched approved requests (see LeaveBalanceViewSet) to avoid
    one query per balance row when listing many users' balances.
    """
    start, end = month_bounds(year, month)
    if requests is None:
        requests = LeaveRequest.objects.filter(
            user=user,
            status=LeaveRequest.Status.APPROVED,
            start_date__lte=end,
            end_date__gte=start,
        )
    else:
        requests = [
            r for r in requests
            if r.start_date <= end and r.end_date >= start
        ]
    full_days = 0
    half_days = 0
    for leave in requests:
        if leave.leave_type == LeaveRequest.Type.FULL_DAY:
            overlap_start = max(leave.start_date, start)
            overlap_end = min(leave.end_date, end)
            full_days += (overlap_end - overlap_start).days + 1
        elif leave.leave_type == LeaveRequest.Type.HALF_DAY:
            half_days += 1
    return full_days, half_days


def attach_usage(balance):
    cached = getattr(balance.user, "approved_requests_cache", None)
    full_used, half_used = month_usage(
        balance.user, balance.year, balance.month, requests=cached
    )
    balance.full_days_used = full_used
    balance.half_days_used = half_used
    return balance


def requested_units(leave_type, start_date, end_date):
    """Return {(year, month): {'full': n, 'half': n}} for a proposed request."""
    units = {}
    if leave_type == LeaveRequest.Type.HALF_DAY:
        key = (start_date.year, start_date.month)
        units.setdefault(key, {"full": 0, "half": 0})["half"] += 1
        return units
    if leave_type == LeaveRequest.Type.EXTRA:
        return units  # extra leave does not consume the monthly quota
    for day in daterange(start_date, end_date):
        key = (day.year, day.month)
        units.setdefault(key, {"full": 0, "half": 0})["full"] += 1
    return units


def check_availability(user, leave_type, start_date, end_date):
    """Raise when a full/half-day request exceeds the monthly entitlement."""
    for (year, month), need in requested_units(leave_type, start_date, end_date).items():
        balance = ensure_balance(user, year, month)
        full_used, half_used = month_usage(user, year, month)
        full_left = balance.full_entitlement + balance.adjustment_full_days - full_used
        half_left = balance.half_entitlement + balance.adjustment_half_days - half_used
        if need["full"] > full_left:
            raise ValidationError(
                f"Insufficient full-day leave for {month:02d}/{year}: "
                f"{max(full_left, 0)} day(s) available, {need['full']} requested."
            )
        if need["half"] > half_left:
            raise ValidationError(
                f"Insufficient half-day leave for {month:02d}/{year}: "
                f"{max(half_left, 0)} half day(s) available, {need['half']} requested."
            )


@retry_on_db_lock
@transaction.atomic
def approve_leave(leave, reviewer, note=""):
    leave = LeaveRequest.objects.select_for_update().get(pk=leave.pk)
    if leave.status != LeaveRequest.Status.PENDING:
        raise ValidationError("Only pending leave requests can be approved.")

    # Serialize concurrent approvals for the same user/month.
    for (year, month) in requested_units(leave.leave_type, leave.start_date, leave.end_date):
        balance = ensure_balance(leave.user, year, month)
        LeaveBalance.objects.select_for_update().filter(pk=balance.pk).first()

    check_availability(leave.user, leave.leave_type, leave.start_date, leave.end_date)

    leave.status = LeaveRequest.Status.APPROVED
    leave.reviewed_by = reviewer
    leave.reviewed_at = timezone.now()
    leave.review_note = note
    leave.save()

    label = leave.get_leave_type_display()
    for day in daterange(leave.start_date, leave.end_date):
        Attendance.objects.update_or_create(
            user=leave.user,
            date=day,
            defaults={
                "status": Attendance.Status.ON_LEAVE,
                "source": Attendance.Source.LEAVE,
                "note": f"Approved leave: {label}",
            },
        )
    return leave


@retry_on_db_lock
@transaction.atomic
def reject_leave(leave, reviewer, note=""):
    leave = LeaveRequest.objects.select_for_update().get(pk=leave.pk)
    if leave.status != LeaveRequest.Status.PENDING:
        raise ValidationError("Only pending leave requests can be rejected.")
    leave.status = LeaveRequest.Status.REJECTED
    leave.reviewed_by = reviewer
    leave.reviewed_at = timezone.now()
    leave.review_note = note
    leave.save()
    return leave
