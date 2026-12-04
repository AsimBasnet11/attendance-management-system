from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.db import retry_on_db_lock
from apps.core.utils import today

from .models import Attendance, AttendanceCorrection


def _get_today_record(user, for_update=False):
    qs = Attendance.objects
    if for_update:
        qs = qs.select_for_update()
    return qs.filter(user=user, date=today()).first()


@retry_on_db_lock
@transaction.atomic
def check_in(user, at=None):
    at = at or timezone.now()
    try:
        record, _ = Attendance.objects.select_for_update().get_or_create(
            user=user, date=today()
        )
    except IntegrityError:
        raise ValidationError("You have already checked in today.")
    if record.status == Attendance.Status.ON_LEAVE:
        raise ValidationError("You are on approved leave today.")
    if record.check_in:
        raise ValidationError("You have already checked in today.")
    record.check_in = at
    record.status = Attendance.Status.PRESENT
    record.source = Attendance.Source.AUTO
    record.save()
    return record


@retry_on_db_lock
@transaction.atomic
def check_out(user, at=None):
    at = at or timezone.now()
    record = _get_today_record(user, for_update=True)
    if not record or not record.check_in:
        raise ValidationError("You must check in before checking out.")
    if record.check_out:
        raise ValidationError("You have already checked out today.")
    if at < record.check_in:
        raise ValidationError("Check-out time cannot be before check-in.")
    # Close an open break automatically so break time is not lost.
    if record.break_in and not record.break_out:
        record.break_out = at
        record.total_break_minutes += max(
            0, int((at - record.break_in).total_seconds() // 60)
        )
    record.check_out = at
    record.save()
    return record


@retry_on_db_lock
@transaction.atomic
def break_in(user, at=None):
    at = at or timezone.now()
    record = _get_today_record(user, for_update=True)
    if not record or not record.check_in:
        raise ValidationError("Check in before starting a break.")
    if record.check_out:
        raise ValidationError("You have already checked out today.")
    if record.break_in and not record.break_out:
        raise ValidationError("A break is already in progress.")
    if record.break_in:
        raise ValidationError("You have already taken your break today.")
    record.break_in = at
    record.break_out = None
    record.save()
    return record


@retry_on_db_lock
@transaction.atomic
def break_out(user, at=None):
    at = at or timezone.now()
    record = _get_today_record(user, for_update=True)
    if not record or not record.break_in:
        raise ValidationError("You have not started a break.")
    if record.break_out:
        raise ValidationError("This break has already ended.")
    if at < record.break_in:
        raise ValidationError("Break-out cannot be before break-in.")
    record.break_out = at
    record.total_break_minutes += max(
        0, int((at - record.break_in).total_seconds() // 60)
    )
    record.save()
    return record


@retry_on_db_lock
@transaction.atomic
def approve_correction(correction, reviewer, note=""):
    correction = AttendanceCorrection.objects.select_for_update().get(pk=correction.pk)
    if correction.status != AttendanceCorrection.Status.PENDING:
        raise ValidationError("Only pending corrections can be approved.")

    attendance, _ = Attendance.objects.select_for_update().get_or_create(
        user=correction.user, date=correction.date
    )

    if not attendance.check_in and not correction.requested_check_in:
        raise ValidationError(
            "A check-in time is required because no attendance exists for this date."
        )

    if correction.requested_check_in:
        attendance.check_in = correction.requested_check_in
    if correction.requested_check_out:
        attendance.check_out = correction.requested_check_out

    if attendance.check_in and attendance.check_out and attendance.check_out < attendance.check_in:
        raise ValidationError("The corrected check-out is before the check-in time.")

    # A correction may revive a leave/absent day, so reset the status for recalc.
    attendance.status = Attendance.Status.PRESENT
    attendance.source = Attendance.Source.CORRECTION
    note_line = f"Correction approved: {correction.reason.strip()}"
    attendance.note = (attendance.note + "\n" + note_line).strip() if attendance.note else note_line
    attendance.save()

    correction.status = AttendanceCorrection.Status.APPROVED
    correction.reviewed_by = reviewer
    correction.reviewed_at = timezone.now()
    correction.review_note = note
    correction.attendance = attendance
    correction.save()
    return correction


@retry_on_db_lock
@transaction.atomic
def reject_correction(correction, reviewer, note=""):
    correction = AttendanceCorrection.objects.select_for_update().get(pk=correction.pk)
    if correction.status != AttendanceCorrection.Status.PENDING:
        raise ValidationError("Only pending corrections can be rejected.")
    correction.status = AttendanceCorrection.Status.REJECTED
    correction.reviewed_by = reviewer
    correction.reviewed_at = timezone.now()
    correction.review_note = note
    correction.save()
    return correction
