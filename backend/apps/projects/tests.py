from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.roles import ensure_roles
from apps.core.testutils import make_user
from apps.projects.models import Project, ProjectAssignment


class ProjectAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.manager = make_user("proj_pm", "project_manager")
        cls.employee = make_user("proj_emp", "employee")
        cls.other = make_user("proj_other", "employee")
        cls.supervisor = make_user("proj_sup", "supervisor")

        cls.p1 = Project.objects.create(code="P-100", name="Alpha", manager=cls.manager, created_by=cls.manager)
        cls.p2 = Project.objects.create(code="P-200", name="Beta", manager=cls.manager, created_by=cls.manager)
        ProjectAssignment.objects.create(project=cls.p1, user=cls.employee, project_role="Developer")

    def test_employee_sees_only_assigned_projects(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/projects/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["code"], "P-100")

    def test_project_manager_sees_all_projects(self):
        client = APIClient()
        client.force_authenticate(self.manager)
        response = client.get("/api/projects/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)

    def test_supervisor_sees_only_assigned_projects(self):
        client = APIClient()
        client.force_authenticate(self.supervisor)
        response = client.get("/api/projects/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

    def test_project_list_query_count_is_bounded(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        client = APIClient()
        client.force_authenticate(self.manager)
        with CaptureQueriesContext(connection) as queries:
            response = client.get("/api/projects/")
        self.assertEqual(response.status_code, 200)
        self.assertLess(len(queries), 20)

    def test_manager_can_create_project(self):
        client = APIClient()
        client.force_authenticate(self.manager)
        response = client.post(
            "/api/projects/",
            {
                "code": "P-300",
                "name": "Gamma",
                "client": "Acme",
                "status": "active",
                "start_date": "2026-01-01",
                "end_date": "2026-06-30",
                "manager_id": self.manager.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["created_by"]["id"], self.manager.id)

    def test_employee_cannot_create_project(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post("/api/projects/", {"code": "P-400", "name": "Nope"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_invalid_project_dates_rejected(self):
        client = APIClient()
        client.force_authenticate(self.manager)
        response = client.post(
            "/api/projects/",
            {
                "code": "P-500",
                "name": "Bad Dates",
                "start_date": "2026-06-30",
                "end_date": "2026-01-01",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_manager_can_assign_and_unassign_members(self):
        client = APIClient()
        client.force_authenticate(self.manager)
        assign = client.post(
            f"/api/projects/{self.p1.id}/assign/",
            {"user_id": self.other.id, "project_role": "QA"},
            format="json",
        )
        self.assertEqual(assign.status_code, 201, assign.data)
        self.assertTrue(
            ProjectAssignment.objects.filter(project=self.p1, user=self.other, is_active=True).exists()
        )

        unassign = client.post(
            f"/api/projects/{self.p1.id}/unassign/",
            {"user_id": self.other.id},
            format="json",
        )
        self.assertEqual(unassign.status_code, 200)
        assignment = ProjectAssignment.objects.get(project=self.p1, user=self.other)
        self.assertFalse(assignment.is_active)

    def test_employee_cannot_assign_members(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post(
            f"/api/projects/{self.p1.id}/assign/",
            {"user_id": self.other.id},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_project_with_worklogs_cannot_be_deleted(self):
        from apps.worklogs.models import WorkLog

        WorkLog.objects.create(
            user=self.employee,
            project=self.p1,
            date=date(2026, 1, 5),
            hours=2,
            description="Worked on the Alpha project dashboard.",
        )
        client = APIClient()
        client.force_authenticate(self.manager)
        response = client.delete(f"/api/projects/{self.p1.id}/")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(Project.objects.filter(pk=self.p1.pk).exists())
