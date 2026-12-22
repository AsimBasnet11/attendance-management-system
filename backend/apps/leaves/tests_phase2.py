"""Phase 2 backend tests: leave rules, balances, boundaries (supplements tests.py)."""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.attendance.models import Attendance
from apps.core.testutils import make_user
from apps.leaves.models import LeaveBalance, LeaveRequest
from apps.leaves.services import ensure_balance, month_usage


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class LeavePhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p2_lv_emp", "employee")
        cls.other = make_user("p2_lv_other", "employee")
        cls.admin = make_user("p2_lv_admin", "administrator")
        cls.supervisor = make_user("p2_lv_sup", "supervisor")

    def _submit(self, client, start, end, leave_type="full_day", period=""):
        payload = {"leave_type": leave_type, "start_date": start.isoformat(), "end_date": end.isoformat(), "reason": "Family commitment requiring a day away from the office."}
        if period:
            payload["half_day_period"] = period
        return client.post("/api/leaves/", payload, format="json")

    def test_reason_length_boundary(self):
        c = client_for(self.employee)
        short = c.post("/api/leaves/", {"leave_type": "extra", "start_date": "2026-03-02", "end_date": "2026-03-02", "reason": "123456789"}, format="json")
        self.assertEqual(short.status_code, 400, short.data)
        exact = c.post("/api/leaves/", {"leave_type": "extra", "start_date": "2026-03-02", "end_date": "2026-03-02", "reason": "1234567890"}, format="json")
        self.assertEqual(exact.status_code, 201, exact.data)

    def test_ninety_day_boundary(self):
        ok = self._submit(client_for(self.employee), date(2026, 1, 1), date(2026, 4, 1), leave_type="extra")
        self.assertEqual(ok.status_code, 201, ok.data)
        too_long = self._submit(client_for(self.other), date(2026, 1, 1), date(2026, 4, 2), leave_type="extra")
        self.assertEqual(too_long.status_code, 400, too_long.data)

    def test_end_before_start_rejected(self):
        r = self._submit(client_for(self.employee), date(2026, 3, 10), date(2026, 3, 9), leave_type="extra")
        self.assertEqual(r.status_code, 400, r.data)

    def test_half_day_on_leap_day_allowed(self):
        r = self._submit(client_for(self.employee), date(2028, 2, 29), date(2028, 2, 29), leave_type="half_day", period="second_half")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(str(r.data["days"]), "0.5")

    def test_pending_requests_do_not_consume_quota_until_approved(self):
        c = client_for(self.employee)
        first = self._submit(c, date(2026, 3, 3), date(2026, 3, 3))
        second = self._submit(c, date(2026, 3, 4), date(2026, 3, 4))
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(second.status_code, 201, second.data)
        admin = client_for(self.admin)
        self.assertEqual(admin.post(f"/api/leaves/{first.data['id']}/approve/", {}, format="json").status_code, 200)
        denied = admin.post(f"/api/leaves/{second.data['id']}/approve/", {}, format="json")
        self.assertEqual(denied.status_code, 400, denied.data)
        balance = ensure_balance(self.employee, 2026, 3)
        self.assertGreaterEqual(balance.full_entitlement - 1, 0)

    def test_reject_then_approve_and_approve_then_reject_rejected(self):
        c = client_for(self.employee)
        a = self._submit(c, date(2026, 4, 6), date(2026, 4, 6), leave_type="extra")
        admin = client_for(self.admin)
        self.assertEqual(admin.post(f"/api/leaves/{a.data['id']}/reject/", {}, format="json").status_code, 200)
        self.assertEqual(admin.post(f"/api/leaves/{a.data['id']}/approve/", {}, format="json").status_code, 400)
        b = self._submit(c, date(2026, 4, 7), date(2026, 4, 7), leave_type="extra")
        self.assertEqual(admin.post(f"/api/leaves/{b.data['id']}/approve/", {}, format="json").status_code, 200)
        self.assertEqual(admin.post(f"/api/leaves/{b.data['id']}/reject/", {}, format="json").status_code, 400)

    def test_cancel_pending_frees_dates_for_new_request(self):
        c = client_for(self.employee)
        created = self._submit(c, date(2026, 5, 4), date(2026, 5, 5), leave_type="extra")
        self.assertEqual(c.delete(f"/api/leaves/{created.data['id']}/").status_code, 204)
        again = self._submit(c, date(2026, 5, 4), date(2026, 5, 5), leave_type="extra")
        self.assertEqual(again.status_code, 201, again.data)

    def test_overlap_touching_endpoint_counts_but_next_day_ok(self):
        admin = client_for(self.admin)
        created = self._submit(client_for(self.employee), date(2026, 6, 8), date(2026, 6, 10), leave_type="extra")
        self.assertEqual(admin.post(f"/api/leaves/{created.data['id']}/approve/", {}, format="json").status_code, 200)
        touching = self._submit(client_for(self.employee), date(2026, 6, 10), date(2026, 6, 11), leave_type="extra")
        self.assertEqual(touching.status_code, 400, touching.data)
        adjacent = self._submit(client_for(self.employee), date(2026, 6, 11), date(2026, 6, 12), leave_type="extra")
        self.assertEqual(adjacent.status_code, 201, adjacent.data)

    def test_weekend_days_inside_leave_range_become_on_leave(self):
        created = self._submit(client_for(self.employee), date(2026, 7, 3), date(2026, 7, 6), leave_type="extra")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(client_for(self.admin).post(f"/api/leaves/{created.data['id']}/approve/", {}, format="json").status_code, 200)
        rows = Attendance.objects.filter(user=self.employee, date__gte=date(2026, 7, 3), date__lte=date(2026, 7, 6))
        self.assertEqual(rows.count(), 4)
        self.assertTrue(all(r.status == "on_leave" for r in rows))

    def test_half_day_approval_marks_full_attendance_day_on_leave(self):
        created = self._submit(client_for(self.employee), date(2026, 8, 3), date(2026, 8, 3), leave_type="half_day", period="first_half")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(client_for(self.admin).post(f"/api/leaves/{created.data['id']}/approve/", {}, format="json").status_code, 200)
        rec = Attendance.objects.get(user=self.employee, date=date(2026, 8, 3))
        self.assertEqual(rec.status, "on_leave")

    def test_extra_leave_approval_does_not_consume_quota(self):
        created = self._submit(client_for(self.employee), date(2026, 9, 7), date(2026, 9, 9), leave_type="extra")
        self.assertEqual(client_for(self.admin).post(f"/api/leaves/{created.data['id']}/approve/", {}, format="json").status_code, 200)
        balance = client_for(self.employee).get("/api/leave-balances/current/")
        self.assertEqual(month_usage(self.employee, 2026, 9), (0, 0))
        self.assertEqual(balance.status_code, 200)

    def test_cross_month_usage_split_unit(self):
        LeaveRequest.objects.create(user=self.employee, leave_type="full_day", start_date=date(2026, 1, 31), end_date=date(2026, 2, 1), reason="Cross month reason for usage.", status="approved")
        self.assertEqual(month_usage(self.employee, 2026, 1), (1, 0))
        self.assertEqual(month_usage(self.employee, 2026, 2), (1, 0))

    def test_december_january_balances_are_separate(self):
        dec = ensure_balance(self.employee, 2026, 12)
        jan = ensure_balance(self.employee, 2027, 1)
        self.assertNotEqual(dec.id, jan.id)
        LeaveRequest.objects.create(user=self.employee, leave_type="full_day", start_date=date(2026, 12, 31), end_date=date(2027, 1, 1), reason="New year break spanning months.", status="approved")
        self.assertEqual(month_usage(self.employee, 2026, 12), (1, 0))
        self.assertEqual(month_usage(self.employee, 2027, 1), (1, 0))

    def test_invalid_month_on_balances_list_is_400(self):
        self.assertEqual(client_for(self.admin).get("/api/leave-balances/?year=2026&month=13").status_code, 400)
        self.assertEqual(client_for(self.employee).get("/api/leave-balances/?year=2026&month=13").status_code, 400)

    def test_employee_cannot_patch_own_balance(self):
        balance = ensure_balance(self.employee, 2026, 3)
        r = client_for(self.employee).patch(f"/api/leave-balances/{balance.id}/", {"adjustment_full_days": 1}, format="json")
        self.assertEqual(r.status_code, 403, r.data)

    def test_balance_adjustment_bounds(self):
        balance = ensure_balance(self.employee, 2026, 10)
        c = client_for(self.admin)
        self.assertEqual(c.patch(f"/api/leave-balances/{balance.id}/", {"adjustment_full_days": 999999}, format="json").status_code, 400)
        self.assertEqual(c.patch(f"/api/leave-balances/{balance.id}/", {"adjustment_half_days": -999999}, format="json").status_code, 400)
        self.assertEqual(c.patch(f"/api/leave-balances/{balance.id}/", {"full_entitlement": 9999}, format="json").status_code, 400)
        ok = c.patch(f"/api/leave-balances/{balance.id}/", {"adjustment_full_days": 2}, format="json")
        self.assertEqual(ok.status_code, 200, ok.data)
