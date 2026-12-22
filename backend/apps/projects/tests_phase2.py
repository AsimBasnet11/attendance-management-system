"""Phase 2 backend tests: projects and assignments (supplements tests.py)."""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.testutils import make_user
from apps.projects.models import Project, ProjectAssignment
from apps.worklogs.models import WorkLog


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class ProjectPhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = make_user("p2_pj_mgr", "project_manager")
        cls.employee = make_user("p2_pj_emp", "employee")
        cls.other = make_user("p2_pj_other", "employee")
        cls.supervisor = make_user("p2_pj_sup", "supervisor")
        cls.inactive = make_user("p2_pj_inactive", "employee", is_active=False)
        cls.p1 = Project.objects.create(code="P2-001", name="Phase2 One", manager=cls.manager, created_by=cls.manager, start_date=date(2026, 2, 1), end_date=date(2026, 3, 1))
        cls.p2 = Project.objects.create(code="P2-002", name="Phase2 Two", manager=cls.manager, created_by=cls.manager)
        ProjectAssignment.objects.create(project=cls.p1, user=cls.employee, project_role="Developer")
        ProjectAssignment.objects.create(project=cls.p1, user=cls.supervisor, project_role="Reviewer")

    def test_manager_updates_project_fields_and_status(self):
        r = client_for(self.manager).patch(f"/api/projects/{self.p1.id}/", {"name": "Phase2 One Renamed", "status": "on_hold"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.name, "Phase2 One Renamed")
        self.assertEqual(self.p1.status, "on_hold")

    def test_employee_cannot_update_project(self):
        self.assertEqual(client_for(self.employee).patch(f"/api/projects/{self.p1.id}/", {"name": "Nope"}, format="json").status_code, 403)

    def test_update_to_duplicate_code_rejected(self):
        r = client_for(self.manager).patch(f"/api/projects/{self.p1.id}/", {"code": "p2-002"}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_update_end_before_start_rejected(self):
        r = client_for(self.manager).patch(f"/api/projects/{self.p1.id}/", {"end_date": "2026-01-15"}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_create_with_inactive_manager_rejected(self):
        r = client_for(self.manager).post("/api/projects/", {"code": "P2-003", "name": "Bad Mgr", "manager_id": self.inactive.id}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_delete_project_without_worklogs_cascades_assignments(self):
        p = Project.objects.create(code="P2-099", name="Delete Me", manager=self.manager, created_by=self.manager)
        ProjectAssignment.objects.create(project=p, user=self.employee)
        r = client_for(self.manager).delete(f"/api/projects/{p.id}/")
        self.assertEqual(r.status_code, 204, r.data)
        self.assertEqual(ProjectAssignment.objects.filter(project_id=p.id).count(), 0)

    def test_assign_nonexistent_and_inactive_users_rejected(self):
        c = client_for(self.manager)
        self.assertEqual(c.post(f"/api/projects/{self.p2.id}/assign/", {"user_id": 999999}, format="json").status_code, 400)
        self.assertEqual(c.post(f"/api/projects/{self.p2.id}/assign/", {"user_id": self.inactive.id}, format="json").status_code, 400)

    def test_reassign_active_member_is_idempotent_single_row(self):
        c = client_for(self.manager)
        r = c.post(f"/api/projects/{self.p1.id}/assign/", {"user_id": self.employee.id, "project_role": "Senior Developer"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        rows = ProjectAssignment.objects.filter(project=self.p1, user=self.employee)
        self.assertEqual(rows.count(), 1)
        self.assertEqual(rows.get().project_role, "Senior Developer")

    def test_unassign_non_member_rejected(self):
        r = client_for(self.manager).post(f"/api/projects/{self.p1.id}/unassign/", {"user_id": self.other.id}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_unassign_then_reassign_reactivates_same_row(self):
        c = client_for(self.manager)
        original_id = ProjectAssignment.objects.get(project=self.p1, user=self.employee).id
        self.assertEqual(c.post(f"/api/projects/{self.p1.id}/unassign/", {"user_id": self.employee.id}, format="json").status_code, 200)
        r = c.post(f"/api/projects/{self.p1.id}/assign/", {"user_id": self.employee.id}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        row = ProjectAssignment.objects.get(project=self.p1, user=self.employee)
        self.assertEqual(row.id, original_id)
        self.assertTrue(row.is_active)
        self.assertIsNone(row.unassigned_on)

    def test_available_users_excludes_assigned_and_inactive(self):
        r = client_for(self.manager).get(f"/api/projects/{self.p1.id}/available-users/")
        self.assertEqual(r.status_code, 200, r.data)
        ids = [u["id"] for u in r.data]
        self.assertIn(self.other.id, ids)
        self.assertNotIn(self.employee.id, ids)
        self.assertNotIn(self.inactive.id, ids)

    def test_assignments_endpoint_active_only(self):
        client_for(self.manager).post(f"/api/projects/{self.p1.id}/unassign/", {"user_id": self.supervisor.id}, format="json")
        r = client_for(self.manager).get(f"/api/projects/{self.p1.id}/assignments/")
        self.assertEqual([a["user"]["id"] for a in r.data], [self.employee.id])

    def test_supervisor_cannot_assign_even_when_assigned(self):
        r = client_for(self.supervisor).post(f"/api/projects/{self.p1.id}/assign/", {"user_id": self.other.id}, format="json")
        self.assertEqual(r.status_code, 403, r.data)

    def test_employee_cannot_assign(self):
        r = client_for(self.employee).post(f"/api/projects/{self.p1.id}/assign/", {"user_id": self.other.id}, format="json")
        self.assertEqual(r.status_code, 403, r.data)
