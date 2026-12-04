from datetime import date, datetime, time, timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role
from apps.accounts.roles import ensure_roles
from apps.attendance.models import Attendance, AttendanceCorrection
from apps.core.testutils import make_user


def dt(day, hour, minute=0):
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


class AttendanceCalculationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("calcuser", "employee")
        cls.day = date(2026, 1, 5)

    def test_full_day_is_present_and_break_is_subtracted(self):
        record = Attendance.objects.create(
            user=self.user,
            date=self.day,
            check_in=dt(self.day, 9),
            check_out=dt(self.day, 18),
            total_break_minutes=30,
        )
        self.assertEqual(record.total_work_minutes, 510)
        self.assertEqual(record.status, Attendance.Status.PRESENT)

    def test_manual_break_times_are_subtracted(self):
        record = Attendance.objects.create(
            user=self.user,
            date=self.day,
            check_in=dt(self.day, 9),
            check_out=dt(self.day, 18),
            break_in=dt(self.day, 12),
            break_out=dt(self.day, 13),
        )
        self.assertEqual(record.total_break_minutes, 60)
        self.assertEqual(record.total_work_minutes, 480)

    def test_half_day_status(self):
        record = Attendance.objects.create(
            user=self.user,
            date=self.day,
            check_in=dt(self.day, 9),
            check_out=dt(self.day, 13),
        )
        self.assertEqual(record.total_work_minutes, 240)
        self.assertEqual(record.status, Attendance.Status.HALF_DAY)

    def test_short_day_is_absent(self):
        record = Attendance.objects.create(
            user=self.user,
            date=self.day,
            check_in=dt(self.day, 9),
            check_out=dt(self.day, 10, 30),
        )
        self.assertEqual(record.status, Attendance.Status.ABSENT)

    def test_checked_in_only_is_present_with_zero_hours(self):
        record = Attendance.objects.create(
            user=self.user, date=self.day, check_in=dt(self.day, 9)
        )
        self.assertEqual(record.total_work_minutes, 0)
        self.assertEqual(record.status, Attendance.Status.PRESENT)

    def test_leave_status_is_not_overwritten(self):
        record = Attendance.objects.create(
            user=self.user,
            date=self.day,
            status=Attendance.Status.ON_LEAVE,
            source=Attendance.Source.LEAVE,
        )
        self.assertEqual(record.status, Attendance.Status.ON_LEAVE)


class AttendanceApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.employee = make_user("att_emp", "employee")
        cls.other = make_user("att_other", "employee")
        cls.supervisor = make_user("att_sup", "supervisor")
        cls.admin = make_user("att_admin", "administrator")
        cls.day = date(2026, 1, 5)
        Attendance.objects.create(
            user=cls.employee, date=cls.day, check_in=dt(cls.day, 9), check_out=dt(cls.day, 18)
        )
        Attendance.objects.create(
            user=cls.other, date=cls.day, check_in=dt(cls.day, 9), check_out=dt(cls.day, 17)
        )

    def test_employee_only_sees_own_attendance(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/attendance/records/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["user"]["id"], self.employee.id)

    def test_supervisor_sees_all_attendance(self):
        client = APIClient()
        client.force_authenticate(self.supervisor)
        response = client.get("/api/attendance/records/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)

    def test_project_manager_can_view_own_attendance(self):
        manager = make_user("att_pm", "project_manager")
        client = APIClient()
        client.force_authenticate(manager)
        response = client.get("/api/attendance/records/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

    def test_employee_cannot_manually_create_attendance(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post(
            "/api/attendance/records/",
            {"date": "2026-01-06", "check_in": dt(date(2026, 1, 6), 9).isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_admin_can_manually_create_attendance_for_employee(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        response = client.post(
            "/api/attendance/records/",
            {
                "user_id": self.employee.id,
                "date": "2026-01-07",
                "check_in": dt(date(2026, 1, 7), 9).isoformat(),
                "check_out": dt(date(2026, 1, 7), 18).isoformat(),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "present")

    def test_duplicate_attendance_rejected(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        response = client.post(
            "/api/attendance/records/",
            {"user_id": self.employee.id, "date": self.day.isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_duplicate_check_in_rejected(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        # employee has a record for the fixed test date but not today
        first = client.post("/api/attendance/records/check-in/")
        self.assertEqual(first.status_code, 200, first.data)
        second = client.post("/api/attendance/records/check-in/")
        self.assertEqual(second.status_code, 400)

    def test_check_out_closes_open_break(self):
        employee = make_user("breakuser", "employee")
        now = timezone.now()
        Attendance.objects.create(
            user=employee,
            date=timezone.localdate(),
            check_in=now - timedelta(hours=2),
            break_in=now - timedelta(hours=1),
            status=Attendance.Status.PRESENT,
        )
        client = APIClient()
        client.force_authenticate(employee)
        response = client.post("/api/attendance/records/check-out/")
        self.assertEqual(response.status_code, 200, response.data)
        record = Attendance.objects.get(user=employee, date=timezone.localdate())
        self.assertIsNotNone(record.check_out)
        self.assertGreaterEqual(record.total_break_minutes, 59)

    def test_break_requires_check_in(self):
        employee = make_user("nobreakuser", "employee")
        client = APIClient()
        client.force_authenticate(employee)
        response = client.post("/api/attendance/records/break-in/")
        self.assertEqual(response.status_code, 400)

    def test_second_break_same_day_rejected(self):
        employee = make_user("onebreakuser", "employee")
        client = APIClient()
        client.force_authenticate(employee)
        self.assertEqual(client.post("/api/attendance/records/check-in/").status_code, 200)
        self.assertEqual(client.post("/api/attendance/records/break-in/").status_code, 200)
        self.assertEqual(client.post("/api/attendance/records/break-out/").status_code, 200)

        second = client.post("/api/attendance/records/break-in/")
        self.assertEqual(second.status_code, 400)
        self.assertIn("already taken", str(second.data))

    def test_invalid_date_filters_return_400(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        for query in ("date_from=not-a-date", "date_to=9999-99-99", "month=not-a-month"):
            response = client.get(f"/api/attendance/records/?{query}")
            self.assertEqual(response.status_code, 400, query)


class CorrectionWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.employee = make_user("corr_emp", "employee")
        cls.supervisor = make_user("corr_sup", "supervisor")
        cls.admin = make_user("corr_admin", "administrator")

    def _create_correction(self, day):
        client = APIClient()
        client.force_authenticate(self.employee)
        return client.post(
            "/api/attendance/corrections/",
            {
                "date": day.isoformat(),
                "requested_check_in": dt(day, 9).isoformat(),
                "requested_check_out": dt(day, 18).isoformat(),
                "reason": "I was at a client site and could not use the attendance portal.",
            },
            format="json",
        )

    def test_employee_submits_and_supervisor_approves(self):
        day = date(2026, 1, 6)
        response = self._create_correction(day)
        self.assertEqual(response.status_code, 201, response.data)
        correction_id = response.data["id"]

        sup_client = APIClient()
        sup_client.force_authenticate(self.supervisor)
        approve = sup_client.post(
            f"/api/attendance/corrections/{correction_id}/approve/",
            {"note": "Verified"},
            format="json",
        )
        self.assertEqual(approve.status_code, 200, approve.data)
        self.assertEqual(approve.data["status"], "approved")
        self.assertEqual(approve.data["reviewed_by"]["id"], self.supervisor.id)

        attendance = Attendance.objects.get(user=self.employee, date=day)
        self.assertEqual(attendance.status, Attendance.Status.PRESENT)
        self.assertEqual(attendance.source, Attendance.Source.CORRECTION)
        self.assertEqual(attendance.total_work_minutes, 540)

    def test_employee_cannot_approve(self):
        day = date(2026, 1, 7)
        response = self._create_correction(day)
        client = APIClient()
        client.force_authenticate(self.employee)
        approve = client.post(
            f"/api/attendance/corrections/{response.data['id']}/approve/", {}, format="json"
        )
        self.assertEqual(approve.status_code, 403)

    def test_duplicate_pending_correction_rejected(self):
        day = date(2026, 1, 8)
        self.assertEqual(self._create_correction(day).status_code, 201)
        self.assertEqual(self._create_correction(day).status_code, 400)

    def test_rejection_does_not_create_attendance(self):
        day = date(2026, 1, 9)
        response = self._create_correction(day)
        sup_client = APIClient()
        sup_client.force_authenticate(self.supervisor)
        rejected = sup_client.post(
            f"/api/attendance/corrections/{response.data['id']}/reject/",
            {"note": "Not enough detail"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(rejected.data["status"], "rejected")
        self.assertFalse(Attendance.objects.filter(user=self.employee, date=day).exists())

    def test_approving_same_correction_twice_rejected(self):
        day = date(2026, 1, 12)
        response = self._create_correction(day)
        sup_client = APIClient()
        sup_client.force_authenticate(self.supervisor)
        first = sup_client.post(
            f"/api/attendance/corrections/{response.data['id']}/approve/", {}, format="json"
        )
        self.assertEqual(first.status_code, 200)
        second = sup_client.post(
            f"/api/attendance/corrections/{response.data['id']}/approve/", {}, format="json"
        )
        self.assertEqual(second.status_code, 400)

    def test_employee_only_sees_own_corrections(self):
        other = make_user("corr_other", "employee")
        AttendanceCorrection.objects.create(
            user=other,
            date=date(2026, 1, 10),
            requested_check_in=dt(date(2026, 1, 10), 9),
            reason="Another employee's correction request.",
        )
        self._create_correction(date(2026, 1, 11))
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/attendance/corrections/")
        self.assertEqual(response.data["count"], 1)
