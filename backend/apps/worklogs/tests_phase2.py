"""Phase 2 backend tests: daily work logs (supplements tests.py)."""
from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from apps.core.testutils import make_user
from apps.core.utils import today
from apps.projects.models import Project, ProjectAssignment
from apps.worklogs.models import WorkLog


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class WorkLogPhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = make_user("p2_wl_mgr", "project_manager")
        cls.employee = make_user("p2_wl_emp", "employee")
        cls.other = make_user("p2_wl_other", "employee")
        cls.p1 = Project.objects.create(code="P2-W1", name="WL One", manager=cls.manager, created_by=cls.manager)
        cls.p2 = Project.objects.create(code="P2-W2", name="WL Two", manager=cls.manager, created_by=cls.manager)
        cls.hold = Project.objects.create(code="P2-W3", name="WL Hold", manager=cls.manager, created_by=cls.manager, status="on_hold")
        for proj in (cls.p1, cls.p2, cls.hold):
            ProjectAssignment.objects.create(project=proj, user=cls.employee, project_role="Developer")
        ProjectAssignment.objects.create(project=cls.p1, user=cls.other, project_role="QA")

    def _payload(self, project, day=date(2026, 2, 3), hours="4", desc="Implemented the export feature and verified it end to end."):
        return {"project_id": project.id, "date": day.isoformat(), "hours": hours, "description": desc}

    def test_exactly_24h_across_two_projects_allowed(self):
        c = client_for(self.employee)
        r1 = c.post("/api/worklogs/", self._payload(self.p1, hours="16"), format="json")
        r2 = c.post("/api/worklogs/", self._payload(self.p2, hours="8"), format="json")
        self.assertEqual(r1.status_code, 201, r1.data)
        self.assertEqual(r2.status_code, 201, r2.data)

    def test_single_entry_over_24h_rejected(self):
        r = client_for(self.employee).post("/api/worklogs/", self._payload(self.p1, hours="24.01"), format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_zero_and_negative_hours_rejected(self):
        for hours in ("0", "-1"):
            with self.subTest(hours=hours):
                r = client_for(self.employee).post("/api/worklogs/", self._payload(self.p1, hours=hours), format="json")
                self.assertEqual(r.status_code, 400, r.data)

    def test_description_length_boundary(self):
        c = client_for(self.employee)
        short = c.post("/api/worklogs/", self._payload(self.p1, desc="123456789"), format="json")
        self.assertEqual(short.status_code, 400, short.data)
        exact = c.post("/api/worklogs/", self._payload(self.p1, desc="1234567890"), format="json")
        self.assertEqual(exact.status_code, 201, exact.data)

    def test_update_exceeding_daily_cap_rejected(self):
        c = client_for(self.employee)
        day = date(2026, 2, 4)
        self.assertEqual(c.post("/api/worklogs/", self._payload(self.p1, day=day, hours="20"), format="json").status_code, 201)
        second = c.post("/api/worklogs/", self._payload(self.p2, day=day, hours="4"), format="json")
        self.assertEqual(second.status_code, 201, second.data)
        r = c.patch(f"/api/worklogs/{second.data['id']}/", {"hours": "5"}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_update_to_future_date_rejected(self):
        c = client_for(self.employee)
        created = c.post("/api/worklogs/", self._payload(self.p1, day=date(2026, 2, 5)), format="json")
        self.assertEqual(created.status_code, 201, created.data)
        future = (today() + timedelta(days=1)).isoformat()
        self.assertEqual(c.patch(f"/api/worklogs/{created.data['id']}/", {"date": future}, format="json").status_code, 400)

    def test_update_into_duplicate_date_rejected(self):
        c = client_for(self.employee)
        d1, d2 = date(2026, 2, 6), date(2026, 2, 9)
        self.assertEqual(c.post("/api/worklogs/", self._payload(self.p1, day=d1), format="json").status_code, 201)
        second = c.post("/api/worklogs/", self._payload(self.p1, day=d2), format="json")
        self.assertEqual(second.status_code, 201, second.data)
        self.assertEqual(c.patch(f"/api/worklogs/{second.data['id']}/", {"date": d1.isoformat()}, format="json").status_code, 400)

    def test_delete_own_worklog(self):
        c = client_for(self.employee)
        created = c.post("/api/worklogs/", self._payload(self.p1, day=date(2026, 2, 10)), format="json")
        self.assertEqual(c.delete(f"/api/worklogs/{created.data['id']}/").status_code, 204)
        self.assertFalse(WorkLog.objects.filter(id=created.data["id"]).exists())

    def test_delete_other_users_worklog_forbidden_manager_allowed(self):
        created = client_for(self.employee).post("/api/worklogs/", self._payload(self.p1, day=date(2026, 2, 11)), format="json")
        self.assertEqual(created.status_code, 201, created.data)
        # Other users' logs are hidden by queryset scoping (404) or denied (403); never deleted.
        self.assertIn(client_for(self.other).delete(f"/api/worklogs/{created.data['id']}/").status_code, (403, 404))
        self.assertEqual(client_for(self.manager).delete(f"/api/worklogs/{created.data['id']}/").status_code, 204)

    def test_on_hold_project_accepts_worklogs(self):
        r = client_for(self.employee).post("/api/worklogs/", self._payload(self.hold, day=date(2026, 2, 12)), format="json")
        self.assertEqual(r.status_code, 201, r.data)

    def test_update_after_unassignment_rejected(self):
        c = client_for(self.employee)
        created = c.post("/api/worklogs/", self._payload(self.p1, day=date(2026, 2, 13)), format="json")
        self.assertEqual(created.status_code, 201, created.data)
        ProjectAssignment.objects.filter(project=self.p1, user=self.employee).update(is_active=False)
        r = c.patch(f"/api/worklogs/{created.data['id']}/", {"description": "Updated the export feature notes after review."}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_employee_user_id_for_other_is_ignored(self):
        payload = self._payload(self.p1, day=date(2026, 2, 16))
        payload["user_id"] = self.other.id
        r = client_for(self.employee).post("/api/worklogs/", payload, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(WorkLog.objects.get(id=r.data["id"]).user_id, self.employee.id)

    def test_manager_creates_worklog_for_employee(self):
        payload = self._payload(self.p1, day=date(2026, 2, 17))
        payload["user_id"] = self.employee.id
        r = client_for(self.manager).post("/api/worklogs/", payload, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(WorkLog.objects.get(id=r.data["id"]).user_id, self.employee.id)

    def test_malformed_user_id_patch_is_400_not_500(self):
        c = client_for(self.employee)
        created = c.post("/api/worklogs/", self._payload(self.p1, day=date(2026, 2, 18)), format="json")
        self.assertEqual(created.status_code, 201, created.data)
        r = c.patch(f"/api/worklogs/{created.data['id']}/", {"user_id": "abc"}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_empty_payload_rejected(self):
        self.assertEqual(client_for(self.employee).post("/api/worklogs/", {}, format="json").status_code, 400)
