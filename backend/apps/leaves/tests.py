from datetime import date, datetime, time

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.roles import ensure_roles
from apps.attendance.models import Attendance
from apps.core.testutils import make_user
from apps.leaves.models import LeaveBalance, LeaveRequest
from apps.leaves.services import ensure_balance


def dt(day, hour=9):
    return timezone.make_aware(datetime.combine(day, time(hour, 0)))


class LeaveBalanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.employee = make_user("leave_bal", "employee")

    def test_default_monthly_balance(self):
        balance = ensure_balance(self.employee, 2026, 1)
        self.assertEqual(balance.full_entitlement, 1)
        self.assertEqual(balance.half_entitlement, 1)
        self.assertEqual(balance.full_available, 1)
        self.assertEqual(balance.half_available, 1)

    def test_current_balance_endpoint(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/leave-balances/current/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["full_available"], 1)
        self.assertEqual(response.data["half_available"], 1)


class LeaveWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.employee = make_user("leave_emp", "employee")
        cls.other = make_user("leave_other", "employee")
        cls.admin = make_user("leave_admin", "administrator")
        cls.supervisor = make_user("leave_sup", "supervisor")

    def _submit(self, client, start, end, leave_type="full_day", half_period="", user_id=None):
        payload = {
            "leave_type": leave_type,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "reason": "Planned personal commitment requiring time away from work.",
        }
        if half_period:
            payload["half_day_period"] = half_period
        if user_id:
            payload["user_id"] = user_id
        return client.post("/api/leaves/", payload, format="json")

    def test_full_day_leave_approval_updates_balance_and_attendance(self):
        day = date(2026, 1, 5)
        client = APIClient()
        client.force_authenticate(self.employee)
        response = self._submit(client, day, day)
        self.assertEqual(response.status_code, 201, response.data)

        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)
        approve = admin_client.post(
            f"/api/leaves/{response.data['id']}/approve/", {"note": "Approved"}, format="json"
        )
        self.assertEqual(approve.status_code, 200, approve.data)
        self.assertEqual(approve.data["status"], "approved")

        attendance = Attendance.objects.get(user=self.employee, date=day)
        self.assertEqual(attendance.status, Attendance.Status.ON_LEAVE)

        balance = LeaveBalance.objects.get(user=self.employee, year=2026, month=1)
        from apps.leaves.services import attach_usage

        attach_usage(balance)
        self.assertEqual(balance.full_available, 0)

    def test_second_full_day_in_same_month_rejected(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        first = self._submit(client, date(2026, 2, 3), date(2026, 2, 3))
        self.assertEqual(first.status_code, 201, first.data)
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)
        admin_client.post(f"/api/leaves/{first.data['id']}/approve/", {}, format="json")

        second = self._submit(client, date(2026, 2, 10), date(2026, 2, 10))
        self.assertEqual(second.status_code, 400)
        self.assertIn("Insufficient full-day", str(second.data))

    def test_half_day_requires_same_start_and_end(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = self._submit(
            client, date(2026, 3, 2), date(2026, 3, 3), "half_day", "first_half"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("same date", str(response.data))

    def test_half_day_requires_period(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = self._submit(client, date(2026, 3, 2), date(2026, 3, 2), "half_day")
        self.assertEqual(response.status_code, 400)

    def test_extra_leave_does_not_consume_quota(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = self._submit(
            client, date(2026, 4, 6), date(2026, 4, 8), "extra"
        )
        self.assertEqual(response.status_code, 201, response.data)
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)
        approve = admin_client.post(f"/api/leaves/{response.data['id']}/approve/", {}, format="json")
        self.assertEqual(approve.status_code, 200, approve.data)

        balance = ensure_balance(self.employee, 2026, 4)
        from apps.leaves.services import attach_usage

        attach_usage(balance)
        self.assertEqual(balance.full_available, 1)
        self.assertEqual(Attendance.objects.filter(user=self.employee, status="on_leave", date__range=(date(2026, 4, 6), date(2026, 4, 8))).count(), 3)

    def test_supervisor_cannot_approve_leave(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = self._submit(client, date(2026, 5, 4), date(2026, 5, 4))
        sup_client = APIClient()
        sup_client.force_authenticate(self.supervisor)
        approve = sup_client.post(f"/api/leaves/{response.data['id']}/approve/", {}, format="json")
        self.assertEqual(approve.status_code, 403)

    def test_approving_same_leave_twice_rejected(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = self._submit(client, date(2026, 11, 2), date(2026, 11, 2))
        self.assertEqual(response.status_code, 201, response.data)

        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)
        first = admin_client.post(
            f"/api/leaves/{response.data['id']}/approve/", {}, format="json"
        )
        self.assertEqual(first.status_code, 200, first.data)
        second = admin_client.post(
            f"/api/leaves/{response.data['id']}/approve/", {}, format="json"
        )
        self.assertEqual(second.status_code, 400)

    def test_invalid_leave_date_filter_returns_400(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/leaves/?date_from=not-a-date")
        self.assertEqual(response.status_code, 400)

    def test_overlapping_leave_rejected(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        first = self._submit(client, date(2026, 6, 8), date(2026, 6, 8))
        self.assertEqual(first.status_code, 201, first.data)
        overlap = self._submit(client, date(2026, 6, 8), date(2026, 6, 9))
        self.assertEqual(overlap.status_code, 400)

    def test_employee_sees_only_own_leave(self):
        LeaveRequest.objects.create(
            user=self.other,
            leave_type=LeaveRequest.Type.FULL_DAY,
            start_date=date(2026, 7, 1),
            end_date=date(2026, 7, 1),
            reason="Another employee's private leave request.",
        )
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/leaves/")
        self.assertEqual(response.data["count"], 0)

    def test_admin_can_submit_leave_for_another_user(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        response = self._submit(
            client, date(2026, 8, 3), date(2026, 8, 3), user_id=self.other.id
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["user"]["id"], self.other.id)

    def test_admin_can_adjust_balance(self):
        balance = ensure_balance(self.other, 2026, 9)
        client = APIClient()
        client.force_authenticate(self.admin)
        response = client.patch(
            f"/api/leave-balances/{balance.id}/",
            {"adjustment_full_days": 2},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["full_available"], 3)

    def test_employee_cannot_cancel_approved_leave(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = self._submit(client, date(2026, 10, 5), date(2026, 10, 5))
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)
        admin_client.post(f"/api/leaves/{response.data['id']}/approve/", {}, format="json")
        cancel = client.delete(f"/api/leaves/{response.data['id']}/")
        self.assertEqual(cancel.status_code, 400)
