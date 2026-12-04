from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.roles import ensure_roles
from apps.core.testutils import make_user


class AuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("loginuser", "employee", password="Secret@123")

    def test_login_returns_tokens_and_user(self):
        client = APIClient()
        response = client.post(
            "/api/auth/login/",
            {"username": "loginuser", "password": "Secret@123"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["username"], "loginuser")
        self.assertIn("attendance.view_attendance", response.data["user"]["permissions"])

    def test_login_with_email(self):
        client = APIClient()
        response = client.post(
            "/api/auth/login/",
            {"username": "loginuser@example.com", "password": "Secret@123"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

    def test_login_rejects_bad_password(self):
        client = APIClient()
        response = client.post(
            "/api/auth/login/",
            {"username": "loginuser", "password": "wrong"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_me_requires_authentication(self):
        self.assertEqual(APIClient().get("/api/auth/me/").status_code, 401)

    def test_me_returns_role_and_permissions(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["role_name"], "Employee")
        self.assertNotIn("accounts.add_user", response.data["permissions"])

    def test_change_password(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post(
            "/api/auth/change-password/",
            {"current_password": "Secret@123", "new_password": "NewSecret@456"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password("NewSecret@456"))

    def test_change_password_rejects_wrong_current(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        response = client.post(
            "/api/auth/change-password/",
            {"current_password": "nope", "new_password": "NewSecret@456"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class BaselinePermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.supervisor = make_user("perm_sup", "supervisor")
        cls.manager = make_user("perm_pm", "project_manager")

    def test_supervisor_gets_baseline_self_service(self):
        perms = self.supervisor.get_all_permissions()
        for code in (
            "leaves.view_leaverequest",
            "leaves.add_leaverequest",
            "projects.view_project",
            "worklogs.add_worklog",
        ):
            self.assertIn(code, perms)

    def test_supervisor_keeps_extra_role_permissions(self):
        self.assertIn(
            "attendance.view_all_attendance",
            self.supervisor.get_all_permissions(),
        )

    def test_manager_gets_attendance_baseline(self):
        perms = self.manager.get_all_permissions()
        for code in (
            "attendance.view_attendance",
            "attendance.add_attendancecorrection",
        ):
            self.assertIn(code, perms)


class UserManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("adminuser", "administrator")
        cls.employee = make_user("plainuser", "employee")
        cls.manager = make_user("pmuser", "project_manager")
        cls.supervisor = make_user("supuser", "supervisor")

    def test_admin_can_list_and_create_users(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        listing = client.get("/api/users/")
        self.assertEqual(listing.status_code, 200)
        self.assertGreaterEqual(listing.data["count"], 4)

        created = client.post(
            "/api/users/",
            {
                "username": "newhire",
                "email": "newhire@example.com",
                "first_name": "New",
                "last_name": "Hire",
                "password": "Password@123",
                "role": self.employee.role_id,
                "department": "QA",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertTrue(created.data["employee_code"].startswith("EMP"))

    def test_employee_cannot_manage_users(self):
        client = APIClient()
        client.force_authenticate(self.employee)
        self.assertEqual(client.get("/api/users/").status_code, 403)

    def test_supervisor_has_no_user_management_access(self):
        client = APIClient()
        client.force_authenticate(self.supervisor)
        self.assertEqual(client.get("/api/users/").status_code, 403)

    def test_user_list_query_count_is_bounded(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        client = APIClient()
        client.force_authenticate(self.admin)
        with CaptureQueriesContext(connection) as queries:
            response = client.get("/api/users/")
        self.assertEqual(response.status_code, 200)
        self.assertLess(len(queries), 20)

    def test_project_manager_can_read_users_but_not_create(self):
        client = APIClient()
        client.force_authenticate(self.manager)
        self.assertEqual(client.get("/api/users/").status_code, 200)
        response = client.post(
            "/api/users/",
            {
                "username": "rogue",
                "email": "rogue@example.com",
                "password": "Password@123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_duplicate_email_rejected(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        response = client.post(
            "/api/users/",
            {
                "username": "other",
                "email": self.employee.email.upper(),
                "password": "Password@123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_role_listing_requires_role_permission(self):
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)
        self.assertEqual(admin_client.get("/api/roles/").status_code, 200)

        employee_client = APIClient()
        employee_client.force_authenticate(self.employee)
        self.assertEqual(employee_client.get("/api/roles/").status_code, 403)
