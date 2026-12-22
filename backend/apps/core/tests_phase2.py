"""Phase 2 backend tests: dashboard summary (supplements app coverage)."""
from datetime import date, datetime, time

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.attendance.models import Attendance
from apps.core.testutils import make_user
from apps.core.utils import today


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def aware(day, hour=9):
    return timezone.make_aware(datetime.combine(day, time(hour, 0)), timezone.get_current_timezone())


class DashboardPhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p2_dash_emp", "employee")
        cls.supervisor = make_user("p2_dash_sup", "supervisor")
        cls.admin = make_user("p2_dash_admin", "administrator")
        cls.manager = make_user("p2_dash_mgr", "project_manager")

    def test_dashboard_leave_balance_matches_current_endpoint_after_approval(self):
        day = today()
        created = client_for(self.employee).post("/api/leaves/", {
            "leave_type": "full_day", "start_date": day.isoformat(), "end_date": day.isoformat(),
            "reason": "Planned personal commitment requiring time away from work.",
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(client_for(self.admin).post(f"/api/leaves/{created.data['id']}/approve/", {}, format="json").status_code, 200)
        current = client_for(self.employee).get("/api/leave-balances/current/")
        dash = client_for(self.employee).get("/api/dashboard/summary/")
        self.assertEqual(dash.status_code, 200, dash.data)
        self.assertEqual(current.data["full_available"], 0)
        self.assertIsNotNone(dash.data["my_leave_balance"])
        self.assertEqual(dash.data["my_leave_balance"]["full_available"], current.data["full_available"])
        self.assertEqual(dash.data["my_leave_balance"]["full_used"], current.data["full_days_used"])

    def test_dashboard_sections_omitted_without_permissions(self):
        data = client_for(self.employee).get("/api/dashboard/summary/").data
        self.assertNotIn("team_attendance_today", data)
        self.assertNotIn("pending_leaves", data)
        self.assertNotIn("user_stats", data)

    def test_dashboard_supervisor_sees_team_section_admin_sees_more(self):
        sup = client_for(self.supervisor).get("/api/dashboard/summary/").data
        self.assertIn("team_attendance_today", sup)
        self.assertIn("pending_corrections", sup)
        admin = client_for(self.admin).get("/api/dashboard/summary/").data
        self.assertIn("pending_leaves", admin)
        self.assertIn("user_stats", admin)

    def test_dashboard_month_aggregates_reconcile_with_records(self):
        first = today().replace(day=1)
        Attendance.objects.create(user=self.employee, date=first, check_in=aware(first, 9), check_out=aware(first, 17))
        dash = client_for(self.employee).get("/api/dashboard/summary/").data
        self.assertEqual(dash["my_month"]["work_minutes"], 480)
        self.assertEqual(dash["my_month"]["records"], 1)

    def test_dashboard_without_balance_row_reports_null_leave(self):
        fresh = make_user("p2_dash_fresh", "employee")
        data = client_for(fresh).get("/api/dashboard/summary/").data
        self.assertIsNone(data["my_leave_balance"])

    def test_dashboard_requires_authentication(self):
        self.assertEqual(APIClient().get("/api/dashboard/summary/").status_code, 401)
