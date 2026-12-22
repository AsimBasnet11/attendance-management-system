"""Phase 3 integration tests: attendance/corrections endpoints + DB rollback."""
from datetime import date, datetime, time

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.attendance.models import Attendance, AttendanceCorrection
from apps.core.testutils import make_user


def aware(day, hour=9):
    return timezone.make_aware(datetime.combine(day, time(hour, 0)), timezone.get_current_timezone())


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class AttendanceEndpointPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p3_a_admin", "administrator", is_superuser=True, is_staff=True)
        cls.employee = make_user("p3_a_emp", "employee")
        cls.other = make_user("p3_a_other", "employee")
        cls.supervisor = make_user("p3_a_sup", "supervisor")

    def test_put_record_full_update(self):
        day = date(2026, 2, 3)
        created = client_for(self.admin).post("/api/attendance/records/", {
            "user_id": self.employee.id, "date": day.isoformat(),
            "check_in": aware(day, 9).isoformat(), "check_out": aware(day, 17).isoformat(),
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        payload = {
            "user_id": self.employee.id, "date": day.isoformat(),
            "check_in": aware(day, 10).isoformat(), "check_out": aware(day, 18).isoformat(),
            "break_in": aware(day, 13).isoformat(),
            "status": "present", "source": "manual", "note": "adjusted",
        }
        payload["break_out"] = timezone.make_aware(datetime(2026, 2, 3, 13, 30), timezone.get_current_timezone()).isoformat()
        r = client_for(self.admin).put(f"/api/attendance/records/{created.data['id']}/", payload, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["total_break_minutes"], 30)
        self.assertEqual(r.data["total_work_minutes"], 450)

    def test_put_record_missing_date_is_400(self):
        day = date(2026, 2, 4)
        created = client_for(self.admin).post("/api/attendance/records/", {
            "user_id": self.employee.id, "date": day.isoformat(), "check_in": aware(day, 9).isoformat(),
        }, format="json")
        r = client_for(self.admin).put(f"/api/attendance/records/{created.data['id']}/", {"check_in": aware(day, 10).isoformat()}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_delete_record_admin_only_and_db_removed(self):
        day = date(2026, 2, 5)
        created = client_for(self.admin).post("/api/attendance/records/", {
            "user_id": self.employee.id, "date": day.isoformat(), "check_in": aware(day, 9).isoformat(),
        }, format="json")
        rid = created.data["id"]
        self.assertEqual(client_for(self.employee).delete(f"/api/attendance/records/{rid}/").status_code, 403)
        self.assertEqual(client_for(self.admin).delete(f"/api/attendance/records/{rid}/").status_code, 204)
        self.assertFalse(Attendance.objects.filter(id=rid).exists())

    def test_record_detail_scoping(self):
        day = date(2026, 2, 6)
        rec = Attendance.objects.create(user=self.other, date=day, check_in=aware(day, 9), check_out=aware(day, 17))
        self.assertEqual(client_for(self.employee).get(f"/api/attendance/records/{rec.id}/").status_code, 404)
        self.assertEqual(client_for(self.supervisor).get(f"/api/attendance/records/{rec.id}/").status_code, 200)
        self.assertEqual(client_for(self.other).get(f"/api/attendance/records/{rec.id}/").status_code, 200)

    def test_duplicate_checkin_via_api_keeps_single_row(self):
        c = client_for(self.employee)
        self.assertEqual(c.post("/api/attendance/records/check-in/").status_code, 200)
        self.assertEqual(c.post("/api/attendance/records/check-in/").status_code, 400)
        from apps.core.utils import today
        self.assertEqual(Attendance.objects.filter(user=self.employee, date=today()).count(), 1)


class CorrectionIntegrationPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p3_c_emp", "employee")
        cls.other = make_user("p3_c_other", "employee")
        cls.supervisor = make_user("p3_c_sup", "supervisor")

    def test_failed_approval_rolls_back_attendance_and_keeps_pending(self):
        day = date(2026, 2, 9)
        rec = Attendance.objects.create(user=self.employee, date=day, check_in=aware(day, 9))
        created = client_for(self.employee).post("/api/attendance/corrections/", {
            "date": day.isoformat(), "requested_check_out": aware(day, 8).isoformat(),
            "reason": "Forgot to check out due to a system outage today.",
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        r = client_for(self.supervisor).post(f"/api/attendance/corrections/{created.data['id']}/approve/", {}, format="json")
        self.assertEqual(r.status_code, 400, r.data)
        rec.refresh_from_db()
        self.assertIsNone(rec.check_out)
        self.assertEqual(rec.total_work_minutes, 0)
        self.assertEqual(AttendanceCorrection.objects.get(id=created.data["id"]).status, "pending")

    def test_correction_detail_scoping(self):
        corr = AttendanceCorrection.objects.create(
            user=self.other, date=date(2026, 2, 10), requested_check_in=aware(date(2026, 2, 10), 9),
            reason="Forgot to check in due to a network outage at office.",
        )
        self.assertEqual(client_for(self.employee).get(f"/api/attendance/corrections/{corr.id}/").status_code, 404)
        self.assertEqual(client_for(self.supervisor).get(f"/api/attendance/corrections/{corr.id}/").status_code, 200)
