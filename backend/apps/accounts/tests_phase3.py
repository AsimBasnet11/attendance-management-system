"""Phase 3 integration tests: accounts endpoints (PUT/detail/filters/me)."""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.core.testutils import make_user


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class UserEndpointPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p3_u_admin", "administrator", is_superuser=True, is_staff=True)
        cls.employee = make_user("p3_u_emp", "employee", department="Engineering")
        cls.other = make_user("p3_u_other", "employee", department="People Ops")

    def test_put_user_full_update_persists(self):
        role_id = Role.objects.get(slug="supervisor").id
        payload = {
            "username": "p3_u_emp", "email": "p3_u_emp@example.com",
            "first_name": "Renamed", "last_name": "Person",
            "employee_code": self.employee.employee_code, "role": role_id,
            "phone": "", "department": "Operations", "designation": "Lead", "is_active": True,
        }
        r = client_for(self.admin).put(f"/api/users/{self.employee.id}/", payload, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.first_name, "Renamed")
        self.assertEqual(self.employee.role.slug, "supervisor")

    def test_put_user_missing_required_email_is_400(self):
        payload = {"username": "p3_u_emp", "first_name": "A", "last_name": "B"}
        self.assertEqual(client_for(self.admin).put(f"/api/users/{self.employee.id}/", payload, format="json").status_code, 400)

    def test_get_user_detail_admin_ok_employee_denied(self):
        self.assertEqual(client_for(self.admin).get(f"/api/users/{self.employee.id}/").status_code, 200)
        self.assertEqual(client_for(self.employee).get(f"/api/users/{self.other.id}/").status_code, 403)
        # Even the own detail needs view_user; /auth/me/ is the self-service path.
        self.assertEqual(client_for(self.employee).get(f"/api/users/{self.employee.id}/").status_code, 403)
        self.assertEqual(client_for(self.employee).get("/api/auth/me/").status_code, 200)

    def test_me_patch_cannot_escalate_privileges(self):
        admin_role = Role.objects.get(slug="administrator").id
        r = client_for(self.employee).patch("/api/auth/me/", {"is_superuser": True, "role": admin_role, "first_name": "Newname"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_superuser)
        self.assertNotEqual(self.employee.role.slug, "administrator")
        self.assertEqual(self.employee.first_name, "Newname")

    def test_user_list_filters_and_search(self):
        c = client_for(self.admin)
        dept = c.get("/api/users/?department=Engineering")
        ids = [u["id"] for u in dept.data["results"]]
        self.assertIn(self.employee.id, ids)
        self.assertNotIn(self.other.id, ids)
        found = c.get(f"/api/users/?search={self.other.employee_code}")
        self.assertEqual([u["id"] for u in found.data["results"]], [self.other.id])
        inactive = c.get("/api/users/?is_active=false")
        self.assertNotIn(self.employee.id, [u["id"] for u in inactive.data["results"]])


class RoleEndpointPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p3_r_admin", "administrator", is_superuser=True, is_staff=True)
        cls.employee = make_user("p3_r_emp", "employee")

    def test_put_role_full_update(self):
        created = client_for(self.admin).post("/api/roles/", {"name": "Editors", "slug": "editors", "description": "draft", "permission_ids": []}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        r = client_for(self.admin).put(f"/api/roles/{created.data['id']}/", {"name": "Editors", "slug": "editors", "description": "final", "permission_ids": []}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["description"], "final")

    def test_delete_unused_custom_role(self):
        created = client_for(self.admin).post("/api/roles/", {"name": "TempDel", "slug": "temp-del", "description": "", "permission_ids": []}, format="json")
        rid = created.data["id"]
        self.assertEqual(client_for(self.admin).delete(f"/api/roles/{rid}/").status_code, 204)
        self.assertFalse(Role.objects.filter(id=rid).exists())

    def test_get_role_detail_and_permissions_grouping(self):
        role = Role.objects.get(slug="supervisor")
        r = client_for(self.admin).get(f"/api/roles/{role.id}/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("attendance.review_correction", r.data["permissions"])
        perms = client_for(self.admin).get("/api/permissions/")
        self.assertEqual(perms.status_code, 200)
        apps = {g["app"] for g in perms.data["results"]}
        self.assertTrue({"accounts", "attendance", "leaves", "projects", "worklogs"} <= apps)
        self.assertEqual(client_for(self.employee).get("/api/permissions/").status_code, 403)
