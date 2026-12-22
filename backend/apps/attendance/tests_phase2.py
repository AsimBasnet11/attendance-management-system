"""Phase 2 backend tests: attendance, breaks, calculation, corrections, timezone."""
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError as DjangoValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.attendance import services
from apps.attendance.models import Attendance, AttendanceCorrection
from apps.core.testutils import make_user
from apps.core.utils import today


def aware(day, hour=9, minute=0, second=0):
    return timezone.make_aware(datetime.combine(day, time(hour, minute, second)), timezone.get_current_timezone())


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class ClockServicePhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p2_clock", "employee")
        cls.other = make_user("p2_clock2", "employee")

    def test_full_day_flow_service_level_durations(self):
        day = today()
        in_at = aware(day, 9)
        rec = services.check_in(self.employee, at=in_at)
        self.assertEqual(rec.date, day)
        services.break_in(self.employee, at=aware(day, 12))
        services.break_out(self.employee, at=aware(day, 12, 30))
        services.check_out(self.employee, at=aware(day, 17))
        rec.refresh_from_db()
        self.assertEqual(rec.total_break_minutes, 30)
        self.assertEqual(rec.total_work_minutes, 450)
        self.assertEqual(rec.status, "present")

    def test_checkout_without_checkin_service_raises(self):
        with self.assertRaises(DjangoValidationError):
            services.check_out(self.other, at=aware(today(), 17))

    def test_break_out_without_break_service_raises(self):
        services.check_in(self.employee, at=aware(today(), 9))
        with self.assertRaises(DjangoValidationError):
            services.break_out(self.employee, at=aware(today(), 12))

    def test_break_in_after_checkout_service_raises(self):
        services.check_in(self.employee, at=aware(today(), 9))
        services.check_out(self.employee, at=aware(today(), 17))
        with self.assertRaises(DjangoValidationError):
            services.break_in(self.employee, at=aware(today(), 18))

    def test_second_break_in_while_open_service_raises(self):
        services.check_in(self.employee, at=aware(today(), 9))
        services.break_in(self.employee, at=aware(today(), 12))
        with self.assertRaises(DjangoValidationError):
            services.break_in(self.employee, at=aware(today(), 12, 15))

    def test_checkin_on_approved_leave_day_service_raises(self):
        Attendance.objects.create(user=self.employee, date=today(), status="on_leave", source="leave")
        with self.assertRaises(DjangoValidationError):
            services.check_in(self.employee, at=aware(today(), 9))

    def test_api_break_out_and_checkout_without_prereqs_are_400(self):
        c = client_for(self.other)
        self.assertEqual(c.post("/api/attendance/records/break-out/").status_code, 400)
        self.assertEqual(c.post("/api/attendance/records/check-out/").status_code, 400)
        self.assertEqual(c.post("/api/attendance/records/break-in/").status_code, 400)


class CalculationBoundaryPhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p2_calc", "employee")

    def _record(self, minutes, break_pair=None, **extra):
        day = date(2026, 2, 3)
        start = aware(day, 9)
        data = dict(user=self.employee, date=day, check_in=start, check_out=start + timedelta(minutes=minutes))
        if break_pair:
            data["break_in"], data["break_out"] = break_pair
        data.update(extra)
        return Attendance.objects.create(**data)

    def test_status_threshold_boundaries(self):
        cases = [(239, "absent"), (240, "half_day"), (419, "half_day"), (420, "present"), (421, "present")]
        for minutes, expected in cases:
            with self.subTest(minutes=minutes):
                self.employee.attendance_records.all().delete()
                rec = self._record(minutes)
                self.assertEqual(rec.total_work_minutes, minutes)
                self.assertEqual(rec.status, expected)

    def test_break_longer_than_span_floors_work_at_zero(self):
        day = date(2026, 2, 4)
        rec = Attendance.objects.create(
            user=self.employee, date=day, check_in=aware(day, 9), check_out=aware(day, 10),
            break_in=aware(day, 9, 15), break_out=aware(day, 12),
        )
        self.assertEqual(rec.total_work_minutes, 0)
        self.assertEqual(rec.status, "absent")

    def test_seconds_are_floored(self):
        day = date(2026, 2, 5)
        start = aware(day, 9)
        rec = Attendance.objects.create(user=self.employee, date=day, check_in=start, check_out=start + timedelta(hours=7, minutes=59, seconds=59))
        self.assertEqual(rec.total_work_minutes, 479)

    def test_manual_pair_larger_than_stored_total_wins(self):
        day = date(2026, 2, 6)
        rec = Attendance.objects.create(
            user=self.employee, date=day, check_in=aware(day, 9), check_out=aware(day, 18),
            break_in=aware(day, 12), break_out=aware(day, 13), total_break_minutes=10,
        )
        self.assertEqual(rec.total_break_minutes, 60)

    def test_legacy_stored_total_larger_than_pair_is_preserved(self):
        day = date(2026, 2, 9)
        rec = Attendance.objects.create(
            user=self.employee, date=day, check_in=aware(day, 9), check_out=aware(day, 18),
            break_in=aware(day, 12), break_out=aware(day, 13), total_break_minutes=90,
        )
        self.assertEqual(rec.total_break_minutes, 90)
        self.assertEqual(rec.total_work_minutes, 450)

    def test_holiday_status_preserved_without_checkin(self):
        rec = Attendance.objects.create(user=self.employee, date=date(2026, 2, 10), status="holiday")
        self.assertEqual(rec.status, "holiday")

    def test_manual_edit_shortening_break_reduces_break_total(self):
        admin = make_user("p2_calc_admin", "administrator", is_superuser=True, is_staff=True)
        c = client_for(admin)
        day = date(2026, 2, 11)
        created = c.post("/api/attendance/records/", {
            "user_id": self.employee.id, "date": day.isoformat(),
            "check_in": aware(day, 9).isoformat(), "check_out": aware(day, 18).isoformat(),
            "break_in": aware(day, 12).isoformat(), "break_out": aware(day, 13).isoformat(),
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["total_break_minutes"], 60)
        patched = c.patch(f"/api/attendance/records/{created.data['id']}/", {"break_out": aware(day, 12, 30).isoformat()}, format="json")
        self.assertEqual(patched.status_code, 200, patched.data)
        self.assertEqual(patched.data["total_break_minutes"], 30)
        self.assertEqual(patched.data["total_work_minutes"], 510)


class TimezonePhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p2_tz", "employee")
        cls.admin = make_user("p2_tz_admin", "administrator", is_superuser=True, is_staff=True)

    def test_checkin_near_midnight_uses_business_date(self):
        tz = timezone.get_current_timezone()
        at = timezone.make_aware(datetime(2026, 2, 12, 0, 30), tz)
        with patch("apps.attendance.services.today", return_value=date(2026, 2, 12)):
            rec = services.check_in(self.employee, at=at)
        self.assertEqual(rec.date, date(2026, 2, 12))
        self.assertEqual(timezone.localtime(rec.check_in).hour, 0)

    def test_manual_create_with_explicit_offset_keeps_wall_clock(self):
        c = client_for(self.admin)
        r = c.post("/api/attendance/records/", {
            "user_id": self.employee.id, "date": "2026-02-13",
            "check_in": "2026-02-13T09:00:00+05:45", "check_out": "2026-02-13T17:00:00+05:45",
        }, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["total_work_minutes"], 480)
        rec = Attendance.objects.get(id=r.data["id"])
        self.assertEqual(timezone.localtime(rec.check_in).hour, 9)


class ManualAttendancePhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p2_man_admin", "administrator", is_superuser=True, is_staff=True)
        cls.employee = make_user("p2_man_emp", "employee")
        cls.other = make_user("p2_man_other", "employee")

    def _create(self, **over):
        day = date(2026, 2, 16)
        payload = {"user_id": self.employee.id, "date": day.isoformat(), "check_in": aware(day, 9).isoformat(), "check_out": aware(day, 18).isoformat()}
        payload.update(over)
        return client_for(self.admin).post("/api/attendance/records/", payload, format="json")

    def test_manual_future_date_rejected(self):
        future = today() + timedelta(days=1)
        self.assertEqual(self._create(date=future.isoformat()).status_code, 400)

    def test_manual_checkout_before_checkin_rejected(self):
        day = date(2026, 2, 16)
        self.assertEqual(self._create(check_out=aware(day, 8).isoformat()).status_code, 400)

    def test_malformed_user_id_patch_is_400_not_500(self):
        created = self._create()
        self.assertEqual(created.status_code, 201, created.data)
        r = client_for(self.admin).patch(f"/api/attendance/records/{created.data['id']}/", {"user_id": "abc"}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_owner_change_patch_rejected(self):
        created = self._create()
        r = client_for(self.admin).patch(f"/api/attendance/records/{created.data['id']}/", {"user_id": self.other.id}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_today_endpoint_shape_before_and_after_checkin(self):
        c = client_for(self.employee)
        before = c.get("/api/attendance/records/today/")
        self.assertEqual(before.status_code, 200)
        self.assertIsNone(before.data["record"])
        self.assertEqual(before.data["date"], today().isoformat())
        services.check_in(self.employee, at=aware(today(), 9))
        after = c.get("/api/attendance/records/today/")
        self.assertIsNotNone(after.data["record"])


class CorrectionPhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p2_cor_emp", "employee")
        cls.other = make_user("p2_cor_other", "employee")
        cls.supervisor = make_user("p2_cor_sup", "supervisor")
        cls.admin = make_user("p2_cor_admin", "administrator", is_superuser=True, is_staff=True)

    def _submit(self, client, day, check_in=None, check_out=None, reason="Forgot to check in due to a network outage at office."):
        payload = {"date": day.isoformat(), "reason": reason}
        if check_in:
            payload["requested_check_in"] = check_in.isoformat()
        if check_out:
            payload["requested_check_out"] = check_out.isoformat()
        return client.post("/api/attendance/corrections/", payload, format="json")

    def test_checkout_only_correction_onto_existing_record(self):
        day = date(2026, 2, 17)
        Attendance.objects.create(user=self.employee, date=day, check_in=aware(day, 9))
        created = self._submit(client_for(self.employee), day, check_out=aware(day, 17))
        self.assertEqual(created.status_code, 201, created.data)
        r = client_for(self.supervisor).post(f"/api/attendance/corrections/{created.data['id']}/approve/", {"note": "verified"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        rec = Attendance.objects.get(user=self.employee, date=day)
        self.assertEqual(rec.total_work_minutes, 480)
        self.assertEqual(rec.source, "correction")

    def test_checkin_only_correction_without_record_creates_record_on_approval(self):
        day = date(2026, 2, 18)
        created = self._submit(client_for(self.employee), day, check_in=aware(day, 9))
        self.assertEqual(created.status_code, 201, created.data)
        r = client_for(self.supervisor).post(f"/api/attendance/corrections/{created.data['id']}/approve/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        rec = Attendance.objects.get(user=self.employee, date=day)
        self.assertEqual(rec.status, "present")
        self.assertEqual(rec.total_work_minutes, 0)

    def test_cancel_own_pending_then_resubmit_allowed(self):
        day = date(2026, 2, 19)
        c = client_for(self.employee)
        created = self._submit(c, day, check_in=aware(day, 9), check_out=aware(day, 17))
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(c.delete(f"/api/attendance/corrections/{created.data['id']}/").status_code, 204)
        self.assertFalse(AttendanceCorrection.objects.filter(id=created.data["id"]).exists())
        self.assertEqual(self._submit(c, day, check_in=aware(day, 9), check_out=aware(day, 17)).status_code, 201)

    def test_cannot_cancel_approved_correction(self):
        day = date(2026, 2, 20)
        c = client_for(self.employee)
        created = self._submit(c, day, check_in=aware(day, 9), check_out=aware(day, 17))
        client_for(self.supervisor).post(f"/api/attendance/corrections/{created.data['id']}/approve/", {}, format="json")
        self.assertEqual(c.delete(f"/api/attendance/corrections/{created.data['id']}/").status_code, 400)

    def test_cannot_cancel_someone_elses_correction(self):
        day = date(2026, 2, 23)
        created = self._submit(client_for(self.employee), day, check_in=aware(day, 9))
        self.assertEqual(client_for(self.other).delete(f"/api/attendance/corrections/{created.data['id']}/").status_code, 404)

    def test_rejected_correction_allows_resubmission(self):
        day = date(2026, 2, 24)
        c = client_for(self.employee)
        created = self._submit(c, day, check_in=aware(day, 9), check_out=aware(day, 17))
        r = client_for(self.supervisor).post(f"/api/attendance/corrections/{created.data['id']}/reject/", {"note": "evidence missing"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self._submit(c, day, check_in=aware(day, 9), check_out=aware(day, 17)).status_code, 201)

    def test_summary_counts_scoped_by_role(self):
        reason = "Forgot to check in due to a network outage at office."
        AttendanceCorrection.objects.create(user=self.employee, date=date(2026, 2, 25), requested_check_in=aware(date(2026, 2, 25), 9), reason=reason, status="pending")
        AttendanceCorrection.objects.create(user=self.other, date=date(2026, 2, 25), requested_check_in=aware(date(2026, 2, 25), 9), reason=reason, status="pending")
        mine = client_for(self.employee).get("/api/attendance/corrections/summary/")
        self.assertEqual(mine.data["pending"], 1)
        theirs = client_for(self.supervisor).get("/api/attendance/corrections/summary/")
        self.assertEqual(theirs.data["pending"], 2)

    def test_manager_cannot_approve_correction(self):
        manager = make_user("p2_cor_mgr", "project_manager")
        day = date(2026, 2, 26)
        created = self._submit(client_for(self.employee), day, check_in=aware(day, 9), check_out=aware(day, 17))
        r = client_for(manager).post(f"/api/attendance/corrections/{created.data['id']}/approve/", {}, format="json")
        self.assertEqual(r.status_code, 403)
