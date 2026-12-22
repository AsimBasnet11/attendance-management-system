"""Phase 4 security tests: role x endpoint direct-access matrix (no UI involved)."""
from datetime import date, datetime, time

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.attendance.models import Attendance, AttendanceCorrection
from apps.core.testutils import make_user
from apps.leaves.models import LeaveRequest
from apps.projects.models import Project, ProjectAssignment
from apps.worklogs.models import WorkLog


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def aware(day, hour=9):
    return timezone.make_aware(datetime.combine(day, time(hour, 0)), timezone.get_current_timezone())


class RoleMatrixPhase4Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p4_admin", "administrator")
        cls.superuser = make_user("p4_super", "employee", is_superuser=True, is_staff=True)
        cls.supervisor = make_user("p4_sup", "supervisor")
        cls.manager = make_user("p4_mgr", "project_manager")
        cls.emp_a = make_user("p4_emp_a", "employee")
        cls.emp_b = make_user("p4_emp_b", "employee")
        # No-role user (baseline only)
        cls.norole = User(username="p4_norole", email="p4_norole@example.com", employee_code="P4NR01", role=None)
        cls.norole.set_password("Password@123")
        cls.norole.save()

        cls.day = date(2026, 2, 3)
        cls.rec_a = Attendance.objects.create(user=cls.emp_a, date=cls.day, check_in=aware(cls.day, 9), check_out=aware(cls.day, 17))
        cls.rec_b = Attendance.objects.create(user=cls.emp_b, date=cls.day, check_in=aware(cls.day, 9), check_out=aware(cls.day, 17))
        cls.corr_a = AttendanceCorrection.objects.create(
            user=cls.emp_a, date=date(2026, 2, 4), requested_check_in=aware(date(2026, 2, 4), 9),
            reason="Forgot to check in due to a network outage at office.")
        cls.leave_a = LeaveRequest.objects.create(
            user=cls.emp_a, leave_type="extra", start_date=date(2026, 3, 2), end_date=date(2026, 3, 2),
            reason="Family commitment requiring time away from the office.")
        cls.p1 = Project.objects.create(code="P4-001", name="Assigned Alpha", manager=cls.manager, created_by=cls.manager)
        cls.p2 = Project.objects.create(code="P4-002", name="Manager Only Beta", manager=cls.manager, created_by=cls.manager)
        for proj, usr in ((cls.p1, cls.emp_a), (cls.p1, cls.supervisor), (cls.p1, cls.norole)):
            ProjectAssignment.objects.create(project=proj, user=usr, project_role="Member")
        cls.log_a = WorkLog.objects.create(user=cls.emp_a, project=cls.p1, date=cls.day, hours="4", description="Completed the assigned alpha task and verified it.")
        cls.log_mgr = WorkLog.objects.create(user=cls.manager, project=cls.p1, date=cls.day, hours="3", description="Coordinated the alpha planning and review session.")

    # ---------- Supervisor ----------
    def test_supervisor_attendance_team_access(self):
        c = client_for(self.supervisor)
        ids = [r["id"] for r in c.get("/api/attendance/records/").data["results"]]
        self.assertIn(self.rec_a.id, ids)
        self.assertIn(self.rec_b.id, ids)
        self.assertEqual(c.get(f"/api/attendance/records/{self.rec_a.id}/").status_code, 200)

    def test_supervisor_can_approve_corrections(self):
        r = client_for(self.supervisor).post(f"/api/attendance/corrections/{self.corr_a.id}/approve/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.data)

    def test_supervisor_cannot_manual_attendance_or_approve_leave(self):
        c = client_for(self.supervisor)
        payload = {"user_id": self.emp_a.id, "date": "2026-02-05", "check_in": aware(date(2026, 2, 5), 9).isoformat()}
        self.assertEqual(c.post("/api/attendance/records/", payload, format="json").status_code, 403)
        self.assertEqual(c.post(f"/api/leaves/{self.leave_a.id}/approve/", {}, format="json").status_code, 403)

    def test_supervisor_leave_and_balance_are_own_only(self):
        c = client_for(self.supervisor)
        ids = [item["id"] for item in c.get("/api/leaves/").data["results"]]
        self.assertNotIn(self.leave_a.id, ids)
        self.assertEqual(c.get(f"/api/leaves/{self.leave_a.id}/").status_code, 404)
        from apps.leaves.services import ensure_balance
        bal = ensure_balance(self.emp_a, 2026, 3)
        self.assertEqual(c.get(f"/api/leave-balances/{bal.id}/").status_code, 404)
        self.assertEqual(c.patch(f"/api/leave-balances/{bal.id}/", {"adjustment_full_days": 1}, format="json").status_code, 403)

    def test_supervisor_projects_assigned_only_no_create_no_assign(self):
        c = client_for(self.supervisor)
        ids = [p["id"] for p in c.get("/api/projects/").data["results"]]
        self.assertIn(self.p1.id, ids)
        self.assertNotIn(self.p2.id, ids)
        self.assertEqual(c.post("/api/projects/", {"code": "P4-SUP", "name": "Nope"}, format="json").status_code, 403)
        self.assertEqual(c.post(f"/api/projects/{self.p1.id}/assign/", {"user_id": self.emp_b.id}, format="json").status_code, 403)
        self.assertEqual(c.post(f"/api/projects/{self.p1.id}/unassign/", {"user_id": self.emp_a.id}, format="json").status_code, 403)

    def test_supervisor_worklogs_own_only_not_team_or_manage(self):
        c = client_for(self.supervisor)
        ids = [w["id"] for w in c.get("/api/worklogs/").data["results"]]
        self.assertNotIn(self.log_a.id, ids)
        self.assertNotIn(self.log_mgr.id, ids)
        self.assertEqual(c.get(f"/api/worklogs/{self.log_a.id}/").status_code, 404)
        self.assertIn(c.delete(f"/api/worklogs/{self.log_a.id}/").status_code, (403, 404))
        self.assertTrue(WorkLog.objects.filter(id=self.log_a.id).exists())

    def test_supervisor_no_user_or_role_admin(self):
        c = client_for(self.supervisor)
        self.assertEqual(c.get("/api/users/").status_code, 403)
        self.assertEqual(c.get("/api/roles/").status_code, 403)
        self.assertEqual(c.get("/api/permissions/").status_code, 403)

    # ---------- Project/WorkLog Manager ----------
    def test_manager_projects_and_assignments_full(self):
        c = client_for(self.manager)
        ids = [p["id"] for p in c.get("/api/projects/").data["results"]]
        self.assertIn(self.p2.id, ids)
        created = c.post("/api/projects/", {"code": "P4-MGR", "name": "Mgr Proj"}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(c.post(f"/api/projects/{self.p2.id}/assign/", {"user_id": self.emp_b.id}, format="json").status_code, 201)

    def test_manager_worklogs_team_and_manage(self):
        c = client_for(self.manager)
        ids = [w["id"] for w in c.get("/api/worklogs/").data["results"]]
        self.assertIn(self.log_a.id, ids)
        patched = c.patch(f"/api/worklogs/{self.log_a.id}/", {"description": "Manager corrected the alpha task notes."}, format="json")
        self.assertEqual(patched.status_code, 200, patched.data)

    def test_manager_no_attendance_team_no_approvals(self):
        c = client_for(self.manager)
        ids = [r["id"] for r in c.get("/api/attendance/records/").data["results"]]
        self.assertNotIn(self.rec_a.id, ids)
        self.assertEqual(c.get(f"/api/attendance/records/{self.rec_a.id}/").status_code, 404)
        self.assertEqual(c.post(f"/api/attendance/corrections/{self.corr_a.id}/approve/", {}, format="json").status_code, 403)
        self.assertEqual(c.post(f"/api/leaves/{self.leave_a.id}/approve/", {}, format="json").status_code, 403)

    def test_manager_can_list_users_but_not_create_or_reset_passwords(self):
        c = client_for(self.manager)
        self.assertEqual(c.get("/api/users/").status_code, 200)
        self.assertEqual(c.post("/api/users/", {"username": "p4_x1", "email": "p4_x1@example.com", "password": "Str0ng@Pass7"}, format="json").status_code, 403)
        self.assertEqual(c.post(f"/api/users/{self.emp_a.id}/set-password/", {"new_password": "Reset@123456"}, format="json").status_code, 403)
        self.assertEqual(c.get("/api/roles/").status_code, 403)

    # ---------- Employee A (direct API attacks) ----------
    def test_employee_cross_user_attendance_blocked(self):
        c = client_for(self.emp_a)
        self.assertEqual(c.get(f"/api/attendance/records/{self.rec_b.id}/").status_code, 404)
        payload = {"user_id": self.emp_b.id, "date": "2026-02-06", "check_in": aware(date(2026, 2, 6), 9).isoformat()}
        self.assertEqual(c.post("/api/attendance/records/", payload, format="json").status_code, 403)
        self.assertEqual(c.patch(f"/api/attendance/records/{self.rec_a.id}/", {"note": "mine"}, format="json").status_code, 403)
        self.assertEqual(c.delete(f"/api/attendance/records/{self.rec_a.id}/").status_code, 403)

    def test_employee_cannot_approve_any_corrections(self):
        c = client_for(self.emp_a)
        self.assertEqual(c.post(f"/api/attendance/corrections/{self.corr_a.id}/approve/", {}, format="json").status_code, 403)
        self.assertEqual(AttendanceCorrection.objects.get(id=self.corr_a.id).status, "pending")

    def test_employee_cannot_approve_or_touch_other_users_leave(self):
        c = client_for(self.emp_a)
        other_leave = LeaveRequest.objects.create(user=self.emp_b, leave_type="extra", start_date=date(2026, 3, 3), end_date=date(2026, 3, 3), reason="Other user leave request for testing purposes.")
        self.assertEqual(c.post(f"/api/leaves/{other_leave.id}/approve/", {}, format="json").status_code, 403)
        self.assertEqual(c.post(f"/api/leaves/{other_leave.id}/reject/", {}, format="json").status_code, 403)
        self.assertEqual(c.get(f"/api/leaves/{other_leave.id}/").status_code, 404)
        self.assertIn(c.patch(f"/api/leaves/{other_leave.id}/", {"reason": "Tampered reason that is long enough."}, format="json").status_code, (403, 404))
        self.assertIn(c.delete(f"/api/leaves/{other_leave.id}/").status_code, (403, 404))
        self.assertEqual(LeaveRequest.objects.get(id=other_leave.id).status, "pending")

    def test_employee_project_assignment_attacks_blocked(self):
        c = client_for(self.emp_a)
        self.assertEqual(c.post("/api/projects/", {"code": "P4-EVL", "name": "Evil"}, format="json").status_code, 403)
        self.assertEqual(c.post(f"/api/projects/{self.p1.id}/assign/", {"user_id": self.emp_b.id}, format="json").status_code, 403)
        self.assertEqual(c.post(f"/api/projects/{self.p1.id}/unassign/", {"user_id": self.emp_b.id}, format="json").status_code, 403)
        self.assertEqual(c.delete(f"/api/projects/{self.p1.id}/").status_code, 403)

    def test_employee_worklog_cross_user_blocked_and_spoof_ignored(self):
        c = client_for(self.emp_a)
        self.assertIn(c.patch(f"/api/worklogs/{self.log_mgr.id}/", {"description": "Tampered manager log description here."}, format="json").status_code, (403, 404))
        payload = {"project_id": self.p1.id, "date": "2026-02-16", "hours": "4", "description": "Completed assigned alpha work for the review.", "user_id": self.emp_b.id}
        r = c.post("/api/worklogs/", payload, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(WorkLog.objects.get(id=r.data["id"]).user_id, self.emp_a.id)

    def test_employee_admin_surfaces_denied(self):
        c = client_for(self.emp_a)
        self.assertEqual(c.get("/api/roles/").status_code, 403)
        self.assertEqual(c.get("/api/permissions/").status_code, 403)
        self.assertEqual(c.post("/api/users/", {"username": "p4_evil", "email": "p4_evil@example.com", "password": "Str0ng@Pass7"}, format="json").status_code, 403)
        from apps.leaves.services import ensure_balance
        bal = ensure_balance(self.emp_a, 2026, 4)
        self.assertEqual(c.patch(f"/api/leave-balances/{bal.id}/", {"adjustment_full_days": 5}, format="json").status_code, 403)

    # ---------- Administrator / superuser / no-role ----------
    def test_administrator_role_can_perform_gated_actions(self):
        c = client_for(self.admin)
        self.assertEqual(c.post(f"/api/attendance/corrections/{self.corr_a.id}/approve/", {}, format="json").status_code, 200)
        self.assertEqual(c.post(f"/api/leaves/{self.leave_a.id}/approve/", {}, format="json").status_code, 200)
        self.assertEqual(c.post(f"/api/projects/{self.p2.id}/assign/", {"user_id": self.emp_b.id}, format="json").status_code, 201)

    def test_superuser_bypasses_role_restrictions(self):
        c = client_for(self.superuser)
        self.assertEqual(c.get("/api/users/").status_code, 200)
        self.assertEqual(c.post("/api/projects/", {"code": "P4-SU", "name": "Super Proj"}, format="json").status_code, 201)

    def test_no_role_user_baseline_self_service_only(self):
        c = client_for(self.norole)
        self.assertEqual(c.post("/api/attendance/records/check-in/").status_code, 200)
        submitted = c.post("/api/attendance/corrections/", {
            "date": "2026-02-10", "requested_check_in": aware(date(2026, 2, 10), 9).isoformat(),
            "reason": "Forgot to check in due to a network outage at office.",
        }, format="json")
        self.assertEqual(submitted.status_code, 201, submitted.data)
        self.assertEqual(c.post(f"/api/attendance/corrections/{submitted.data['id']}/approve/", {}, format="json").status_code, 403)
        ids = [p["id"] for p in c.get("/api/projects/").data["results"]]
        self.assertEqual(ids, [self.p1.id])
        self.assertEqual(c.get("/api/users/").status_code, 403)
