"""Phase 2 backend tests: user management, passwords, tokens, roles (supplements tests.py)."""
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.accounts.roles import ensure_roles
from apps.core.testutils import make_user

VALID = "Str0ng@Pass7"


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def login(username, password):
    return APIClient().post("/api/auth/login/", {"username": username, "password": password}, format="json")


class UserCreationPhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.admin = make_user("p2_admin", "administrator", is_staff=True, is_superuser=True)
        cls.employee = make_user("p2_emp", "employee")
        cls.manager = make_user("p2_mgr", "project_manager")

    def _payload(self, **over):
        data = {
            "username": "p2_newhire",
            "email": "p2_newhire@example.com",
            "first_name": "New",
            "last_name": "Hire",
            "password": VALID,
            "role": Role.objects.get(slug="employee").id,
        }
        data.update(over)
        return data

    def test_create_success_auto_employee_code_and_role_assignment(self):
        r = client_for(self.admin).post("/api/users/", self._payload(role=Role.objects.get(slug="supervisor").id), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["employee_code"].startswith("EMP"))
        self.assertEqual(r.data["role_name"], "Supervisor")
        self.assertTrue(User.objects.get(username="p2_newhire").check_password(VALID))

    def test_create_missing_password_rejected(self):
        payload = self._payload()
        payload.pop("password")
        r = client_for(self.admin).post("/api/users/", payload, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(User.objects.filter(username="p2_newhire").exists())

    def test_create_missing_email_rejected(self):
        payload = self._payload()
        payload.pop("email")
        self.assertEqual(client_for(self.admin).post("/api/users/", payload, format="json").status_code, 400)

    def test_create_missing_username_rejected(self):
        payload = self._payload()
        payload.pop("username")
        self.assertEqual(client_for(self.admin).post("/api/users/", payload, format="json").status_code, 400)

    def test_create_weak_passwords_rejected(self):
        for weak in ("Ab1!", "12345678", "password"):
            with self.subTest(password=weak):
                r = client_for(self.admin).post("/api/users/", self._payload(password=weak), format="json")
                self.assertEqual(r.status_code, 400, r.data)

    def test_create_duplicate_username_case_insensitive(self):
        self.assertEqual(client_for(self.admin).post("/api/users/", self._payload(username="P2_EMP"), format="json").status_code, 400)

    def test_create_duplicate_employee_code_case_insensitive(self):
        r = client_for(self.admin).post("/api/users/", self._payload(employee_code=self.employee.employee_code.lower()), format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_create_invalid_email_rejected(self):
        self.assertEqual(client_for(self.admin).post("/api/users/", self._payload(email="not-an-email"), format="json").status_code, 400)

    def test_create_nonexistent_role_rejected(self):
        self.assertEqual(client_for(self.admin).post("/api/users/", self._payload(role=999999), format="json").status_code, 400)

    def test_create_forbidden_for_manager_employee_supervisor(self):
        supervisor = make_user("p2_sup", "supervisor")
        for user in (self.manager, self.employee, supervisor):
            with self.subTest(user=user.username):
                self.assertEqual(client_for(user).post("/api/users/", self._payload(), format="json").status_code, 403)


class UserUpdateDeletePhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.admin = make_user("p2_admin2", "administrator", is_staff=True, is_superuser=True)
        cls.employee = make_user("p2_emp2", "employee")
        cls.other = make_user("p2_other2", "employee")
        cls.manager = make_user("p2_mgr2", "project_manager")

    def test_admin_updates_profile_and_role(self):
        role_id = Role.objects.get(slug="supervisor").id
        r = client_for(self.admin).patch(f"/api/users/{self.employee.id}/", {"department": "People Ops", "role": role_id}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.department, "People Ops")
        self.assertEqual(self.employee.role.slug, "supervisor")

    def test_employee_cannot_update_other_user(self):
        r = client_for(self.employee).patch(f"/api/users/{self.other.id}/", {"department": "X"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_manager_cannot_update_user(self):
        r = client_for(self.manager).patch(f"/api/users/{self.employee.id}/", {"department": "X"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_admin_cannot_deactivate_self(self):
        r = client_for(self.admin).patch(f"/api/users/{self.admin.id}/", {"is_active": False}, format="json")
        self.assertEqual(r.status_code, 400, r.data)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_admin_cannot_change_own_role(self):
        r = client_for(self.admin).patch(f"/api/users/{self.admin.id}/", {"role": Role.objects.get(slug="employee").id}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_admin_cannot_delete_self(self):
        r = client_for(self.admin).delete(f"/api/users/{self.admin.id}/")
        self.assertEqual(r.status_code, 400, r.data)
        self.assertTrue(User.objects.filter(id=self.admin.id).exists())

    def test_admin_deletes_employee(self):
        r = client_for(self.admin).delete(f"/api/users/{self.employee.id}/")
        self.assertEqual(r.status_code, 204, r.data)
        self.assertFalse(User.objects.filter(id=self.employee.id).exists())

    def test_employee_cannot_delete_user(self):
        self.assertEqual(client_for(self.employee).delete(f"/api/users/{self.other.id}/").status_code, 403)

    def test_deactivated_user_cannot_login_and_existing_token_dies(self):
        tokens = login("p2_emp2", "Password@123")
        self.assertEqual(tokens.status_code, 200, tokens.data)
        access = tokens.data["access"]
        self.assertEqual(client_for(self.admin).patch(f"/api/users/{self.employee.id}/", {"is_active": False}, format="json").status_code, 200)
        self.assertEqual(login("p2_emp2", "Password@123").status_code, 400)
        me = APIClient()
        me.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(me.get("/api/auth/me/").status_code, 401)

    def test_inactive_user_has_no_permissions_unit(self):
        self.employee.is_active = False
        self.assertEqual(self.employee.get_all_permissions(), set())
        self.assertFalse(self.employee.has_perm("attendance.view_attendance"))


class PasswordPhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.admin = make_user("p2_admin3", "administrator", is_staff=True, is_superuser=True)
        cls.superuser = make_user("p2_root", "administrator", is_staff=True, is_superuser=True)
        cls.employee = make_user("p2_emp3", "employee")

    def test_admin_set_password_then_login_with_new(self):
        r = client_for(self.admin).post(f"/api/users/{self.employee.id}/set-password/", {"new_password": "N3w@Passw0rd"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(login("p2_emp3", "N3w@Passw0rd").status_code, 200)
        self.assertEqual(login("p2_emp3", "Password@123").status_code, 400)

    def test_admin_set_password_weak_rejected_old_kept(self):
        r = client_for(self.admin).post(f"/api/users/{self.employee.id}/set-password/", {"new_password": "password"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(login("p2_emp3", "Password@123").status_code, 200)

    def test_employee_cannot_set_other_password(self):
        other = make_user("p2_emp3b", "employee")
        r = client_for(self.employee).post(f"/api/users/{other.id}/set-password/", {"new_password": "N3w@Passw0rd"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_change_user_only_role_cannot_reset_superuser_password(self):
        outsider = make_user("p2_outsider", "employee")
        perm = Permission.objects.get(content_type__app_label="accounts", codename="change_user")
        outsider.user_permissions.add(perm)
        r = client_for(outsider).post(f"/api/users/{self.superuser.id}/set-password/", {"new_password": "Hacked@12345"}, format="json")
        self.assertEqual(r.status_code, 403, r.data)
        self.assertEqual(login("p2_root", "Password@123").status_code, 200)

    def test_change_password_revokes_existing_refresh_tokens(self):
        tokens = login("p2_emp3", "Password@123")
        self.assertEqual(tokens.status_code, 200, tokens.data)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens.data['access']}")
        r = c.post("/api/auth/change-password/", {"current_password": "Password@123", "new_password": "Changed@12345"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        refreshed = APIClient().post("/api/auth/refresh/", {"refresh": tokens.data["refresh"]}, format="json")
        self.assertEqual(refreshed.status_code, 401, refreshed.data)
        self.assertEqual(login("p2_emp3", "Changed@12345").status_code, 200)

    def test_admin_set_password_revokes_target_refresh_tokens(self):
        tokens = login("p2_emp3", "Password@123")
        self.assertEqual(tokens.status_code, 200, tokens.data)
        r = client_for(self.admin).post(f"/api/users/{self.employee.id}/set-password/", {"new_password": "Reset@123456"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        refreshed = APIClient().post("/api/auth/refresh/", {"refresh": tokens.data["refresh"]}, format="json")
        self.assertEqual(refreshed.status_code, 401, refreshed.data)


class TokenLifecyclePhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.employee = make_user("p2_tok", "employee")

    def test_refresh_rotation_old_refresh_rejected(self):
        tokens = login("p2_tok", "Password@123").data
        anon = APIClient()
        r1 = anon.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(r1.status_code, 200, r1.data)
        self.assertNotEqual(r1.data["refresh"], tokens["refresh"])
        r2 = anon.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(r2.status_code, 401, r2.data)

    def test_logout_blacklists_refresh(self):
        tokens = login("p2_tok", "Password@123").data
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(c.post("/api/auth/logout/", {"refresh": tokens["refresh"]}, format="json").status_code, 200)
        self.assertEqual(APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code, 401)

    def test_logout_without_refresh_token_is_400(self):
        tokens = login("p2_tok", "Password@123").data
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(c.post("/api/auth/logout/", {}, format="json").status_code, 400)


class RolePhase2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.admin = make_user("p2_radmin", "administrator", is_staff=True, is_superuser=True)

    def test_system_role_slug_cannot_be_changed(self):
        role = Role.objects.get(slug="supervisor")
        r = client_for(self.admin).patch(f"/api/roles/{role.id}/", {"slug": "renamed-supervisor"}, format="json")
        self.assertEqual(r.status_code, 400, r.data)
        role.refresh_from_db()
        self.assertEqual(role.slug, "supervisor")

    def test_custom_role_slug_can_be_changed(self):
        c = client_for(self.admin)
        created = c.post("/api/roles/", {"name": "Temp Role", "slug": "temp-role", "description": "x", "permission_ids": []}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        r = c.patch(f"/api/roles/{created.data['id']}/", {"slug": "temp-role-v2"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["slug"], "temp-role-v2")

    def test_delete_system_role_rejected(self):
        role = Role.objects.get(slug="employee")
        self.assertEqual(client_for(self.admin).delete(f"/api/roles/{role.id}/").status_code, 400)

    def test_delete_role_in_use_rejected(self):
        role = Role.objects.create(name="In Use", slug="in-use-role")
        in_use = make_user("p2_inuse", "employee")
        in_use.role = role
        in_use.save()
        self.assertEqual(client_for(self.admin).delete(f"/api/roles/{role.id}/").status_code, 400)

    def test_no_role_user_still_gets_baseline_permissions(self):
        user = User(username="p2_norole", email="p2_norole@example.com", employee_code="NOROLE1", role=None)
        user.set_password("Password@123")
        user.save()
        r = login("p2_norole", "Password@123")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn("leaves.add_leaverequest", r.data["user"]["permissions"])
        self.assertNotIn("leaves.approve_leave", r.data["user"]["permissions"])
