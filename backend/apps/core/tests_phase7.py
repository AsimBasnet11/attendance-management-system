"""Phase 7 security probes: injection, XSS-as-data, token forgery, password storage, mass assignment.
All against the isolated test DB with dedicated test accounts; no destructive payloads mutate schema/data."""
import base64
import json
from datetime import datetime, timedelta, timezone as dt_timezone

import jwt as pyjwt
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.testutils import make_user
from apps.projects.models import Project, ProjectAssignment


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


class SqlInjectionPhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p7_admin", "administrator", is_superuser=True, is_staff=True)
        cls.emp = make_user("p7_emp", "employee")
        cls.emp2 = make_user("p7_emp2", "employee")

    def test_search_tautology_probe_returns_no_extra_rows(self):
        before = User.objects.count()
        r = client_for(self.admin).get("/api/users/", {"search": "' OR '1'='1"})
        self.assertEqual(r.status_code, 200)
        self.assertLess(r.data["count"], before)
        self.assertEqual(User.objects.count(), before)

    def test_search_drop_table_payload_is_inert(self):
        before = User.objects.count()
        r = client_for(self.admin).get("/api/users/", {"search": "; DROP TABLE users; --"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(User.objects.count(), before)
        self.assertTrue(User.objects.filter(username="p7_emp").exists())

    def test_boolean_filter_garbage_rejected_not_silently_unfiltered(self):
        # Regression: NullBooleanField cleans garbage to None and django-filter
        # then applies no filter (inactive users leaked into an is_active query).
        # StrictDjangoFilterBackend must reject it with a 400 instead.
        make_user("p7_emp_inactive", "employee", is_active=False)
        r = client_for(self.admin).get("/api/users/", {"is_active": "1 OR 1=1"})
        self.assertEqual(r.status_code, 400, r.data)
        ok = client_for(self.admin).get("/api/users/", {"is_active": "true"})
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(all(u["is_active"] for u in ok.data["results"]))

    def test_ordering_injection_is_ignored_not_executed(self):
        r = client_for(self.admin).get("/api/users/", {"ordering": "-date; DROP TABLE users"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(User.objects.filter(username="p7_emp").exists())

    def test_login_injection_attempts_fail(self):
        anon = APIClient()
        for payload in (
            {"username": "p7_admin'--", "password": "anything123"},
            {"username": "p7_admin", "password": "' OR '1'='1"},
            {"username": "p7_admin' OR '1'='1' --", "password": "x"},
        ):
            with self.subTest(payload=payload):
                self.assertEqual(anon.post("/api/auth/login/", payload, format="json").status_code, 400)

    def test_path_id_injection_is_404(self):
        r = client_for(self.admin).get("/api/users/1%20OR%201=1/")
        self.assertEqual(r.status_code, 404)


class XssAsDataPhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p7_xss_admin", "administrator", is_superuser=True, is_staff=True)
        cls.emp = make_user("p7_xss_emp", "employee")
        cls.mgr = make_user("p7_xss_mgr", "project_manager")
        cls.proj = Project.objects.create(code="P7-XSS", name="XSS Proj", manager=cls.mgr, created_by=cls.mgr)
        ProjectAssignment.objects.create(project=cls.proj, user=cls.emp, project_role="Dev")

    def test_stored_script_payloads_are_json_data_not_html(self):
        payload = {
            "username": "p7_xss_victim",
            "email": "p7_xss_victim@example.com",
            "first_name": "<script>alert(1)</script>",
            "last_name": "<img src=x onerror=alert(1)>",
            "password": "Str0ng@Pass7",
        }
        r = client_for(self.admin).post("/api/users/", payload, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        detail = client_for(self.admin).get(f"/api/users/{r.data['id']}/")
        self.assertEqual(detail.status_code, 200)
        self.assertTrue(detail["Content-Type"].startswith("application/json"))
        self.assertEqual(detail.data["first_name"], "<script>alert(1)</script>")

    def test_worklog_html_payload_is_data(self):
        r = client_for(self.emp).post("/api/worklogs/", {
            "project_id": self.proj.id, "date": "2026-12-01", "hours": "2",
            "description": "<script>alert(document.cookie)</script> did the work today.",
        }, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        listing = client_for(self.emp).get("/api/worklogs/")
        self.assertTrue(listing["Content-Type"].startswith("application/json"))
        self.assertTrue(any("<script>" in w["description"] for w in listing.data["results"]))

    def test_reflected_search_payload_returns_json_content_type(self):
        r = client_for(self.admin).get("/api/users/", {"search": "<script>alert(1)</script>"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("application/json"))


class UnsafeInputPhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p7_ui_admin", "administrator", is_superuser=True, is_staff=True)
        cls.emp = make_user("p7_ui_emp", "employee")

    def test_pickle_content_type_rejected_415(self):
        c = client_for(self.admin)
        pickle_bytes = bytes([128, 4, 149, 3, 0, 0, 0, 0, 0, 0, 0, 75, 1, 46])
        r = c.post("/api/users/", data=pickle_bytes, content_type="application/x-pickle")
        self.assertEqual(r.status_code, 415)

    def test_nested_object_injection_in_fields_is_400(self):
        c = client_for(self.admin)
        r = c.post("/api/users/", {"username": {"$gt": ""}, "email": "x@example.com", "password": "Str0ng@Pass7"}, format="json")
        self.assertEqual(r.status_code, 400, r.data)
        r2 = client_for(self.emp).post("/api/leaves/", {
            "leave_type": "full_day", "start_date": {"$gte": "2020-01-01"}, "end_date": "2026-12-01",
            "reason": "A sufficiently long reason for leave.",
        }, format="json")
        self.assertEqual(r2.status_code, 400, r2.data)

    def test_multipart_file_upload_has_no_surface(self):
        from apps.worklogs.models import WorkLog
        before = WorkLog.objects.count()
        r = client_for(self.emp).post("/api/worklogs/", {
            "file": SimpleUploadedFile("evil.html", b"<script>alert(1)</script>", content_type="text/html"),
        }, format="multipart")
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(WorkLog.objects.count(), before)


class TokenForgeryPhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.emp = make_user("p7_tok_emp", "employee")
        cls.victim = make_user("p7_tok_victim", "administrator", is_superuser=True, is_staff=True)

    def _valid_access(self):
        r = APIClient().post("/api/auth/login/", {"username": "p7_tok_emp", "password": "Password@123"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        return r.data["access"]

    def test_alg_none_token_rejected(self):
        now = datetime.now(tz=dt_timezone.utc)
        header = b64url(json.dumps({"alg": "none", "typ": "JWT"}).encode())
        payload = b64url(json.dumps({
            "token_type": "access", "user_id": self.victim.id,
            "exp": int((now + timedelta(hours=1)).timestamp()), "iat": int(now.timestamp()), "jti": "forged",
        }).encode())
        forged = f"{header}.{payload}."
        c = APIClient(); c.credentials(HTTP_AUTHORIZATION=f"Bearer {forged}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)

    def test_payload_user_swap_without_resigning_rejected(self):
        token = self._valid_access()
        head, payload_b64, sig = token.split(".")
        payload = json.loads(base64.urlsafe_b64decode(payload_b64 + "=" * (-len(payload_b64) % 4)))
        payload["user_id"] = self.victim.id
        swapped = f"{head}.{b64url(json.dumps(payload).encode())}.{sig}"
        c = APIClient(); c.credentials(HTTP_AUTHORIZATION=f"Bearer {swapped}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)

    def test_wrong_signing_key_rejected(self):
        now = datetime.now(tz=dt_timezone.utc)
        forged = pyjwt.encode({
            "token_type": "access", "user_id": self.victim.id,
            "exp": int((now + timedelta(hours=1)).timestamp()), "iat": int(now.timestamp()), "jti": "wrong-key",
        }, "attacker-controlled-secret", algorithm="HS256")
        c = APIClient(); c.credentials(HTTP_AUTHORIZATION=f"Bearer {forged}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)


class PasswordStoragePhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.emp = make_user("p7_pw_emp", "employee", password="Same@Pass123")
        cls.emp2 = make_user("p7_pw_emp2", "employee", password="Same@Pass123")
        cls.admin = make_user("p7_pw_admin", "administrator", is_superuser=True, is_staff=True)

    def test_passwords_hashed_with_pbkdf2_and_salted(self):
        self.emp.refresh_from_db(); self.emp2.refresh_from_db()
        self.assertTrue(self.emp.password.startswith("pbkdf2_sha256$"))
        self.assertNotIn("Same@Pass123", self.emp.password)
        self.assertNotEqual(self.emp.password, self.emp2.password)

    def test_password_material_never_in_api_responses(self):
        login = APIClient().post("/api/auth/login/", {"username": "p7_pw_emp", "password": "Same@Pass123"}, format="json")
        self.assertNotIn("password", login.data["user"])
        detail = client_for(self.admin).get(f"/api/users/{self.emp.id}/")
        self.assertNotIn("password", detail.data)
        created = client_for(self.admin).post("/api/users/", {
            "username": "p7_pw_new", "email": "p7_pw_new@example.com", "password": "Str0ng@Pass7",
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertNotIn("password", created.data)


class AuthErrorHandlingPhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.emp = make_user("p7_ae_emp", "employee", password="Right@Pass123")
        cls.inactive = make_user("p7_ae_inactive", "employee", password="Right@Pass123", is_active=False)

    def test_login_errors_are_generic_and_identical(self):
        anon = APIClient()
        messages = set()
        for payload in (
            {"username": "p7_ae_emp", "password": "wrong-password"},
            {"username": "no_such_user", "password": "Right@Pass123"},
            {"username": "p7_ae_inactive", "password": "Right@Pass123"},
        ):
            r = anon.post("/api/auth/login/", payload, format="json")
            self.assertEqual(r.status_code, 400)
            messages.add(r.data["detail"])
        self.assertEqual(messages, {"Invalid username or password."})


class MassAssignmentPhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p7_ma_admin", "administrator", is_superuser=True, is_staff=True)
        cls.emp = make_user("p7_ma_emp", "employee")

    def test_create_user_cannot_self_promote_to_superuser(self):
        r = client_for(self.admin).post("/api/users/", {
            "username": "p7_ma_new", "email": "p7_ma_new@example.com", "password": "Str0ng@Pass7",
            "is_superuser": True, "is_staff": True,
        }, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        created = User.objects.get(username="p7_ma_new")
        self.assertFalse(created.is_superuser)
        self.assertFalse(created.is_staff)

    def test_me_patch_cannot_escalate_staff_or_superuser(self):
        r = client_for(self.emp).patch("/api/auth/me/", {"is_staff": True, "is_superuser": True}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.emp.refresh_from_db()
        self.assertFalse(self.emp.is_staff)
        self.assertFalse(self.emp.is_superuser)


class SensitiveDataPhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p7_sd_admin", "administrator", is_superuser=True, is_staff=True)
        cls.emp = make_user("p7_sd_emp", "employee")

    def test_error_bodies_contain_no_traceback(self):
        c = client_for(self.admin)
        r = c.post("/api/users/", {"username": {"bad": "type"}}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertNotIn(b"Traceback", r.content)
        r2 = c.get("/api/definitely-not-a-route/")
        self.assertEqual(r2.status_code, 404)
        self.assertNotIn(b"Traceback", r2.content)
        self.assertIn("detail", r2.json())

    def test_assignment_user_summary_currently_includes_email_characterisation(self):
        mgr = make_user("p7_sd_mgr", "project_manager")
        proj = Project.objects.create(code="P7-SD", name="SD Proj", manager=mgr, created_by=mgr)
        ProjectAssignment.objects.create(project=proj, user=self.emp, project_role="Dev")
        r = client_for(mgr).get(f"/api/projects/{proj.id}/")
        self.assertEqual(r.status_code, 200)
        emails = [a["user"]["email"] for a in r.data["assignments"]]
        self.assertIn(self.emp.email, emails)
