"""Phase 3 integration tests: leave endpoints, PUT/detail/FK/sweep behaviour."""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.attendance.models import Attendance
from apps.core.testutils import make_user
from apps.leaves.models import LeaveBalance, LeaveRequest
from apps.leaves.services import ensure_balance


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class LeaveEndpointPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p3_l_emp", "employee")
        cls.other = make_user("p3_l_other", "employee")
        cls.admin = make_user("p3_l_admin", "administrator")
        cls.inactive = make_user("p3_l_inactive", "employee", is_active=False)

    def _submit(self, client, start, end, leave_type="extra"):
        return client.post("/api/leaves/", {
            "leave_type": leave_type, "start_date": start.isoformat(), "end_date": end.isoformat(),
            "reason": "Family commitment requiring time away from the office.",
        }, format="json")

    def test_put_leave_full_update_persists(self):
        created = self._submit(client_for(self.employee), date(2026, 3, 2), date(2026, 3, 3))
        self.assertEqual(created.status_code, 201, created.data)
        r = client_for(self.employee).put(f"/api/leaves/{created.data['id']}/", {
            "leave_type": "extra", "start_date": "2026-03-09", "end_date": "2026-03-10",
            "reason": "Family commitment requiring time away from the office.",
        }, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        db = LeaveRequest.objects.get(id=created.data["id"])
        self.assertEqual(db.start_date, date(2026, 3, 9))
        self.assertEqual(str(db.days), "2.0")

    def test_put_approved_leave_rejected(self):
        created = self._submit(client_for(self.employee), date(2026, 3, 16), date(2026, 3, 16))
        self.assertEqual(client_for(self.admin).post(f"/api/leaves/{created.data['id']}/approve/", {}, format="json").status_code, 200)
        r = client_for(self.employee).put(f"/api/leaves/{created.data['id']}/", {
            "leave_type": "extra", "start_date": "2026-03-17", "end_date": "2026-03-17",
            "reason": "Family commitment requiring time away from the office.",
        }, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_leave_detail_scoping(self):
        mine = self._submit(client_for(self.employee), date(2026, 4, 6), date(2026, 4, 6))
        self.assertEqual(client_for(self.employee).get(f"/api/leaves/{mine.data['id']}/").status_code, 200)
        self.assertEqual(client_for(self.other).get(f"/api/leaves/{mine.data['id']}/").status_code, 404)
        self.assertEqual(client_for(self.admin).get(f"/api/leaves/{mine.data['id']}/").status_code, 200)

    def test_balance_detail_scoping_and_current_write_method(self):
        bal = ensure_balance(self.employee, 2026, 5)
        self.assertEqual(client_for(self.employee).get(f"/api/leave-balances/{bal.id}/").status_code, 200)
        self.assertEqual(client_for(self.other).get(f"/api/leave-balances/{bal.id}/").status_code, 404)
        self.assertEqual(client_for(self.admin).get(f"/api/leave-balances/{bal.id}/").status_code, 200)
        self.assertEqual(client_for(self.employee).put("/api/leave-balances/current/", {}, format="json").status_code, 405)

    def test_approved_leave_persists_attendance_rows_and_survives_cancel_attempt(self):
        created = self._submit(client_for(self.employee), date(2026, 6, 1), date(2026, 6, 2))
        self.assertEqual(client_for(self.admin).post(f"/api/leaves/{created.data['id']}/approve/", {}, format="json").status_code, 200)
        rows = Attendance.objects.filter(user=self.employee, date__in=[date(2026, 6, 1), date(2026, 6, 2)])
        self.assertEqual(rows.count(), 2)
        self.assertEqual(client_for(self.employee).delete(f"/api/leaves/{created.data['id']}/").status_code, 400)
        self.assertEqual(Attendance.objects.filter(user=self.employee, date__in=[date(2026, 6, 1), date(2026, 6, 2)]).count(), 2)

    def test_status_filter_returns_only_matching(self):
        self._submit(client_for(self.employee), date(2026, 7, 6), date(2026, 7, 6))
        approved = self._submit(client_for(self.other), date(2026, 7, 6), date(2026, 7, 6))
        client_for(self.admin).post(f"/api/leaves/{approved.data['id']}/approve/", {}, format="json")
        r = client_for(self.admin).get("/api/leaves/?status=pending")
        self.assertTrue(all(item["status"] == "pending" for item in r.data["results"]))

    def test_admin_balance_sweep_skips_inactive_users(self):
        r = client_for(self.admin).get("/api/leave-balances/?year=2026&month=11")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(LeaveBalance.objects.filter(user=self.employee, year=2026, month=11).exists())
        self.assertFalse(LeaveBalance.objects.filter(user=self.inactive, year=2026, month=11).exists())
