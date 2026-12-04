from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.roles import ensure_roles
from apps.core.testutils import make_user
from apps.projects.models import Project, ProjectAssignment
from apps.worklogs.models import WorkLog

WORK_DATE = date(2026, 1, 5)


class WorkLogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.manager = make_user("wl_pm", "project_manager")
        cls.employee = make_user("wl_emp", "employee")
        cls.other = make_user("wl_other", "employee")
        cls.p1 = Project.objects.create(code="WL-1", name="Worklog One", manager=cls.manager, created_by=cls.manager)
        cls.p2 = Project.objects.create(code="WL-2", name="Worklog Two", manager=cls.manager, created_by=cls.manager)
        cls.p3 = Project.objects.create(code="WL-3", name="Unassigned", manager=cls.manager, created_by=cls.manager)
        ProjectAssignment.objects.create(project=cls.p1, user=cls.employee, project_role="Developer")
        ProjectAssignment.objects.create(project=cls.p2, user=cls.employee, project_role="Developer")
        ProjectAssignment.objects.create(project=cls.p1, user=cls.other, project_role="QA")

    def _payload(self, project, **overrides):
        data = {
            "project_id": project.id,
            "date": WORK_DATE.isoformat(),
            "hours": "4.5",
            "description": "Completed the assigned dashboard implementation and tests.",
        }
        data.update(overrides)
        return data

    def test_employee_creates_worklog_on_assigned_project(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post("/api/worklogs/", self._payload(self.p1), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["project"]["code"], "WL-1")
        self.assertEqual(response.data["user"]["id"], self.employee.id)

    def test_worklog_on_unassigned_project_rejected(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post("/api/worklogs/", self._payload(self.p3), format="json")
        self.assertEqual(response.status_code, 400)

    def test_duplicate_project_date_rejected(self):
        WorkLog.objects.create(
            user=self.employee,
            project=self.p1,
            date=WORK_DATE,
            hours=2,
            description="Initial work on the project dashboard.",
        )
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post("/api/worklogs/", self._payload(self.p1), format="json")
        self.assertEqual(response.status_code, 400)

    def test_total_daily_hours_cannot_exceed_24(self):
        WorkLog.objects.create(
            user=self.employee,
            project=self.p2,
            date=WORK_DATE,
            hours=20,
            description="Long deployment and migration session.",
        )
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post("/api/worklogs/", self._payload(self.p1, hours="5"), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("24", str(response.data))

    def test_invalid_month_filter_rejected(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/worklogs/?month=not-a-month")
        self.assertEqual(response.status_code, 400)

    def test_future_worklog_rejected(self):
        future = (date.today() + timedelta(days=2)).isoformat()
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post(
            "/api/worklogs/", self._payload(self.p1, date=future), format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_completed_project_rejects_new_worklogs(self):
        self.p1.status = Project.Status.COMPLETED
        self.p1.save(update_fields=["status"])
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post("/api/worklogs/", self._payload(self.p1), format="json")
        self.assertEqual(response.status_code, 400)

    def test_employee_only_sees_own_worklogs(self):
        WorkLog.objects.create(
            user=self.other,
            project=self.p1,
            date=WORK_DATE,
            hours=3,
            description="QA regression suite execution for the release.",
        )
        WorkLog.objects.create(
            user=self.employee,
            project=self.p1,
            date=WORK_DATE,
            hours=4,
            description="Feature development for the customer portal.",
        )
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/worklogs/")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["user"]["id"], self.employee.id)

    def test_manager_sees_all_worklogs(self):
        WorkLog.objects.create(
            user=self.other, project=self.p1, date=WORK_DATE, hours=3,
            description="QA regression suite execution for the release.",
        )
        client = APIClient()
        client.force_authenticate(self.manager)
        response = client.get("/api/worklogs/")
        self.assertEqual(response.data["count"], 1)

    def test_employee_cannot_edit_someone_elses_worklog(self):
        log = WorkLog.objects.create(
            user=self.other, project=self.p1, date=WORK_DATE, hours=3,
            description="QA regression suite execution for the release.",
        )
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.patch(
            f"/api/worklogs/{log.id}/", {"hours": "1"}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_manager_can_edit_someone_elses_worklog(self):
        log = WorkLog.objects.create(
            user=self.other, project=self.p1, date=WORK_DATE, hours=3,
            description="QA regression suite execution for the release.",
        )
        client = APIClient()
        client.force_authenticate(self.manager)
        response = client.patch(
            f"/api/worklogs/{log.id}/",
            {"description": "Reviewed and corrected the QA work log entry."},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
