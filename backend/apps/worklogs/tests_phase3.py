"""Phase 3 integration tests: worklog PUT/detail/types/filters."""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.core.testutils import make_user
from apps.projects.models import Project, ProjectAssignment
from apps.worklogs.models import WorkLog


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class WorkLogEndpointPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = make_user("p3_w_mgr", "project_manager")
        cls.employee = make_user("p3_w_emp", "employee")
        cls.other = make_user("p3_w_other", "employee")
        cls.p1 = Project.objects.create(code="P3-W1", name="Integ WL", manager=cls.manager, created_by=cls.manager)
        ProjectAssignment.objects.create(project=cls.p1, user=cls.employee, project_role="Developer")
        ProjectAssignment.objects.create(project=cls.p1, user=cls.other, project_role="QA")

    def _create(self, client, day, hours="4"):
        return client.post("/api/worklogs/", {
            "project_id": self.p1.id, "date": day.isoformat(), "hours": hours,
            "description": "Completed the assigned integration work and verified it.",
        }, format="json")

    def test_put_worklog_full_update_persists(self):
        created = self._create(client_for(self.employee), date(2026, 2, 3), hours="4")
        self.assertEqual(created.status_code, 201, created.data)
        r = client_for(self.employee).put(f"/api/worklogs/{created.data['id']}/", {
            "project_id": self.p1.id, "date": "2026-02-03", "hours": "6.5",
            "description": "Completed the assigned integration work and verified it fully.",
        }, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        db = WorkLog.objects.get(id=created.data["id"])
        self.assertEqual(str(db.hours), "6.50")

    def test_put_worklog_missing_description_is_400(self):
        created = self._create(client_for(self.employee), date(2026, 2, 4))
        r = client_for(self.employee).put(f"/api/worklogs/{created.data['id']}/", {
            "project_id": self.p1.id, "date": "2026-02-04", "hours": "4",
        }, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_worklog_detail_scoping(self):
        created = self._create(client_for(self.employee), date(2026, 2, 5))
        self.assertEqual(client_for(self.employee).get(f"/api/worklogs/{created.data['id']}/").status_code, 200)
        self.assertEqual(client_for(self.other).get(f"/api/worklogs/{created.data['id']}/").status_code, 404)
        self.assertEqual(client_for(self.manager).get(f"/api/worklogs/{created.data['id']}/").status_code, 200)

    def test_other_user_put_is_rejected_and_row_unchanged(self):
        created = self._create(client_for(self.employee), date(2026, 2, 6), hours="4")
        r = client_for(self.other).put(f"/api/worklogs/{created.data['id']}/", {
            "project_id": self.p1.id, "date": "2026-02-06", "hours": "9",
            "description": "Hijacked entry that must never be saved to the record.",
        }, format="json")
        self.assertIn(r.status_code, (403, 404))
        self.assertEqual(str(WorkLog.objects.get(id=created.data["id"]).hours), "4.00")

    def test_wrong_types_rejected(self):
        c = client_for(self.employee)
        base = {"project_id": self.p1.id, "date": "2026-02-09", "hours": "4", "description": "Completed the assigned integration work and verified it."}
        for key, bad in (("hours", "abc"), ("project_id", "abc"), ("date", "2026-13-01")):
            with self.subTest(field=key):
                payload = dict(base)
                payload[key] = bad
                self.assertEqual(c.post("/api/worklogs/", payload, format="json").status_code, 400)

    def test_project_and_ordering_filters(self):
        c = client_for(self.employee)
        self._create(c, date(2026, 2, 10), hours="2")
        self._create(c, date(2026, 2, 11), hours="8")
        filtered = c.get(f"/api/worklogs/?project={self.p1.id}&month=2026-02")
        self.assertTrue(all(item["project"]["id"] == self.p1.id for item in filtered.data["results"]))
        ordered = c.get("/api/worklogs/?month=2026-02&ordering=hours")
        hours = [float(item["hours"]) for item in ordered.data["results"]]
        self.assertEqual(hours, sorted(hours))
