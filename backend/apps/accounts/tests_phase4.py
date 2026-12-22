"""Phase 4 security tests: authentication edge cases, token lifecycle, permission immediacy."""
from datetime import timedelta

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.models import Role, User
from apps.attendance.models import AttendanceCorrection
from apps.core.testutils import make_user


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def login(username, password="Password@123"):
    return APIClient().post("/api/auth/login/", {"username": username, "password": password}, format="json")


class LoginEdgePhase4Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p4_login", "employee", password="Secret@123")

    def test_empty_and_missing_credentials_rejected(self):
        anon = APIClient()
        for payload in ({}, {"username": "p4_login"}, {"password": "Secret@123"}, {"username": "", "password": ""}, {"username": "   ", "password": "Secret@123"}):
            with self.subTest(payload=payload):
                self.assertEqual(anon.post("/api/auth/login/", payload, format="json").status_code, 400)

    def test_unknown_username_and_unknown_email_rejected(self):
        self.assertEqual(login("no_such_user", "Secret@123").status_code, 400)
        self.assertEqual(login("ghost@example.com", "Secret@123").status_code, 400)

    def test_password_is_case_sensitive(self):
        self.assertEqual(APIClient().post("/api/auth/login/", {"username": "p4_login", "password": "secret@123"}, format="json").status_code, 400)

    def test_whitespace_padded_username_accepted(self):
        r = APIClient().post("/api/auth/login/", {"username": "  p4_login  ", "password": "Secret@123"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)

    def test_no_self_service_password_reset_endpoint_exists(self):
        anon = APIClient()
        for url in ("/api/auth/reset-password/", "/api/auth/forgot-password/", "/api/auth/password-reset/"):
            with self.subTest(url=url):
                self.assertEqual(anon.post(url, {"username": "p4_login"}, format="json").status_code, 404)


class TokenEdgePhase4Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p4_tok_emp", "employee")
        cls.admin = make_user("p4_tok_admin", "administrator", is_superuser=True, is_staff=True)

    def _login_tokens(self):
        r = login("p4_tok_emp")
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def test_refresh_token_cannot_be_used_as_access_token(self):
        tokens = self._login_tokens()
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['refresh']}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)

    def test_expired_refresh_token_rejected(self):
        token = RefreshToken.for_user(self.employee)
        token.set_exp(lifetime=timedelta(seconds=-10))
        r = APIClient().post("/api/auth/refresh/", {"refresh": str(token)}, format="json")
        self.assertEqual(r.status_code, 401, r.data)

    def test_expired_access_recovers_via_valid_refresh(self):
        tokens = self._login_tokens()
        expired = AccessToken.for_user(self.employee)
        expired.set_exp(lifetime=timedelta(seconds=-10))
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {str(expired)}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)
        refreshed = APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(refreshed.status_code, 200, refreshed.data)
        c2 = APIClient()
        c2.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.data['access']}")
        self.assertEqual(c2.get("/api/auth/me/").status_code, 200)

    def test_malformed_authorization_headers_rejected(self):
        tokens = self._login_tokens()
        headers = [
            "Bearer",
            "Bearer ",
            f"Token {tokens['access']}",
            tokens["access"],
            f"Bearer {tokens['access']} extra",
        ]
        for header in headers:
            with self.subTest(header=header[:18]):
                c = APIClient()
                c.credentials(HTTP_AUTHORIZATION=header)
                self.assertEqual(c.get("/api/auth/me/").status_code, 401)

    def test_lowercase_bearer_scheme_rejected_characterisation(self):
        # SimpleJWT treats the scheme case-sensitively (AUTH_HEADER_TYPES=("Bearer",)).
        tokens = self._login_tokens()
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"bearer {tokens['access']}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)

    def test_multiple_simultaneous_sessions_independent(self):
        a = self._login_tokens()
        b = self._login_tokens()
        self.assertNotEqual(a["refresh"], b["refresh"])
        anon = APIClient()
        a2 = anon.post("/api/auth/refresh/", {"refresh": a["refresh"]}, format="json")
        b2 = anon.post("/api/auth/refresh/", {"refresh": b["refresh"]}, format="json")
        self.assertEqual(a2.status_code, 200, a2.data)
        self.assertEqual(b2.status_code, 200, b2.data)
        # Logging out session B must not kill session A.
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {b2.data['access']}")
        self.assertEqual(c.post("/api/auth/logout/", {"refresh": b2.data["refresh"]}, format="json").status_code, 200)
        self.assertEqual(anon.post("/api/auth/refresh/", {"refresh": b2.data["refresh"]}, format="json").status_code, 401)
        self.assertEqual(anon.post("/api/auth/refresh/", {"refresh": a2.data["refresh"]}, format="json").status_code, 200)

    def test_access_token_survives_logout_until_expiry_characterisation(self):
        tokens = self._login_tokens()
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(c.post("/api/auth/logout/", {"refresh": tokens["refresh"]}, format="json").status_code, 200)
        # Stateless JWT: access token remains usable until its own expiry (<=60m default).
        self.assertEqual(c.get("/api/auth/me/").status_code, 200)
        self.assertEqual(APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code, 401)

    def test_inactive_user_refresh_token_rejected(self):
        tokens = self._login_tokens()
        self.assertEqual(client_for(self.admin).patch(f"/api/users/{self.employee.id}/", {"is_active": False}, format="json").status_code, 200)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)
        self.assertEqual(APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code, 401)

    def test_deleted_user_tokens_rejected(self):
        tokens = self._login_tokens()
        self.assertEqual(client_for(self.admin).delete(f"/api/users/{self.employee.id}/").status_code, 204)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)
        self.assertEqual(APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code, 401)


class PermissionImmediacyPhase4Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.reviewer = make_user("p4_rev", "employee")
        cls.employee = make_user("p4_rev_emp", "employee")
        role = Role.objects.create(name="Reviewers", slug="reviewers")
        from django.contrib.auth.models import Permission
        perm = Permission.objects.get(content_type__app_label="attendance", codename="review_correction")
        role.permissions.add(perm)
        cls.reviewer.role = role
        cls.reviewer.save()

    def _correction(self, day):
        from datetime import datetime, time
        from django.utils import timezone
        start = timezone.make_aware(datetime.combine(day, time(9, 0)))
        end = timezone.make_aware(datetime.combine(day, time(17, 0)))
        return AttendanceCorrection.objects.create(
            user=self.employee, date=day, requested_check_in=start, requested_check_out=end,
            reason="Forgot to check in due to a network outage at office.",
        )

    def test_role_permission_removal_takes_effect_on_existing_token_immediately(self):
        from datetime import date
        c1 = self._correction(date(2026, 2, 3))
        c2 = self._correction(date(2026, 2, 4))
        client = client_for(self.reviewer)
        self.assertEqual(client.post(f"/api/attendance/corrections/{c1.id}/approve/", {}, format="json").status_code, 200)
        role = Role.objects.get(slug="reviewers")
        perm = role.permissions.get(codename="review_correction")
        role.permissions.remove(perm)
        fresh = User.objects.get(id=self.reviewer.id)
        self.assertEqual(client_for(fresh).post(f"/api/attendance/corrections/{c2.id}/approve/", {}, format="json").status_code, 403)
        # Direct permission grant restores access immediately too.
        from django.contrib.auth.models import Permission
        self.reviewer.user_permissions.add(Permission.objects.get(content_type__app_label="attendance", codename="review_correction"))
        self.reviewer.refresh_from_db()
        fresh2 = User.objects.get(id=self.reviewer.id)
        self.assertEqual(client_for(fresh2).post(f"/api/attendance/corrections/{c2.id}/approve/", {}, format="json").status_code, 200)
