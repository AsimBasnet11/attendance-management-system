"""Phase 3 integration tests: project endpoints, PUT/detail/FK cascades."""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.core.testutils import make_user
from apps.projects.models import Project, ProjectAssignment


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class ProjectEndpointPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = make_user("p3_p_mgr", "project_manager")
        cls.employee = make_user("p3_p_emp", "employee")
        cls.other = make_user("p3_p_other", "employee")
        cls.p1 = Project.objects.create(code="P3-001", name="Integ One", manager=cls.manager, created_by=cls.manager, start_date=date(2026, 2, 1), end_date=date(2026, 3, 1))
        cls.p2 = Project.objects.create(code="P3-002", name="Integ Two", manager=cls.manager, created_by=cls.manager)
        ProjectAssignment.objects.create(project=cls.p1, user=cls.employee, project_role="Developer")

    def test_put_project_full_update_persists(self):
        payload = {
            "code": "P3-001", "name": "Integ One v2", "description": "updated", "client": "Acme",
            "status": "active", "start_date": "2026-02-01", "end_date": "2026-04-01", "manager_id": self.manager.id,
        }
        r = client_for(self.manager).put(f"/api/projects/{self.p1.id}/", payload, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.name, "Integ One v2")
        self.assertEqual(self.p1.client, "Acme")

    def test_put_project_missing_name_is_400(self):
        r = client_for(self.manager).put(f"/api/projects/{self.p1.id}/", {"code": "P3-001"}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_project_detail_scoping(self):
        self.assertEqual(client_for(self.employee).get(f"/api/projects/{self.p1.id}/").status_code, 200)
        self.assertEqual(client_for(self.employee).get(f"/api/projects/{self.p2.id}/").status_code, 404)
        self.assertEqual(client_for(self.employee).get(f"/api/projects/{self.p2.id}/assignments/").status_code, 404)
        self.assertEqual(client_for(self.manager).get(f"/api/projects/{self.p2.id}/").status_code, 200)

    def test_employee_cannot_delete_project(self):
        self.assertEqual(client_for(self.employee).delete(f"/api/projects/{self.p1.id}/").status_code, 403)

    def test_assign_default_project_role_is_member(self):
        r = client_for(self.manager).post(f"/api/projects/{self.p2.id}/assign/", {"user_id": self.employee.id}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["project_role"], "Member")

    def test_deleting_user_cascades_assignments_project_survives(self):
        victim = make_user("p3_p_victim", "employee")
        ProjectAssignment.objects.create(project=self.p2, user=victim)
        self.assertEqual(client_for(self.manager).delete(f"/api/users/{victim.id}/").status_code, 403)
        admin = make_user("p3_p_admin", "administrator", is_superuser=True, is_staff=True)
        self.assertEqual(client_for(admin).delete(f"/api/users/{victim.id}/").status_code, 204)
        self.assertEqual(ProjectAssignment.objects.filter(user_id=victim.id).count(), 0)
        self.assertTrue(Project.objects.filter(id=self.p2.id).exists())
