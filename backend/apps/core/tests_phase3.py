"""Phase 3 integration tests: cross-cutting API behaviour (auth matrix, tokens,
malformed input, invalid ids/methods, pagination envelope, CORS, unknown paths)."""
from datetime import timedelta

from django.test import Client, TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import Role
from apps.core.testutils import make_user


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class UnauthenticatedMatrixPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p3_admin", "administrator", is_superuser=True, is_staff=True)

    def test_every_api_family_rejects_anonymous_requests(self):
        endpoints = [
            ("get", "/api/auth/me/"),
            ("patch", "/api/auth/me/"),
            ("post", "/api/auth/logout/"),
            ("post", "/api/auth/change-password/"),
            ("get", "/api/users/"),
            ("post", "/api/users/"),
            ("get", "/api/users/1/"),
            ("get", "/api/roles/"),
            ("post", "/api/roles/"),
            ("get", "/api/permissions/"),
            ("get", "/api/attendance/records/"),
            ("post", "/api/attendance/records/"),
            ("get", "/api/attendance/records/today/"),
            ("post", "/api/attendance/records/check-in/"),
            ("get", "/api/attendance/corrections/"),
            ("get", "/api/attendance/corrections/summary/"),
            ("post", "/api/attendance/corrections/1/approve/"),
            ("get", "/api/leaves/"),
            ("post", "/api/leaves/"),
            ("get", "/api/leaves/1/"),
            ("get", "/api/leave-balances/"),
            ("get", "/api/leave-balances/current/"),
            ("patch", "/api/leave-balances/1/"),
            ("get", "/api/projects/"),
            ("post", "/api/projects/"),
            ("get", "/api/projects/1/"),
            ("post", "/api/projects/1/assign/"),
            ("get", "/api/projects/1/available-users/"),
            ("get", "/api/worklogs/"),
            ("post", "/api/worklogs/"),
            ("get", "/api/worklogs/1/"),
            ("get", "/api/dashboard/summary/"),
        ]
        anon = APIClient()
        for method, url in endpoints:
            with self.subTest(method=method, url=url):
                response = getattr(anon, method)(url, {}, format="json") if method in ("post", "patch") else getattr(anon, method)(url)
                self.assertEqual(response.status_code, 401, f"{method} {url} -> {response.status_code}")


class TokenRejectionPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = make_user("p3_tok", "employee")

    def test_garbage_and_tampered_tokens_rejected(self):
        login = APIClient().post("/api/auth/login/", {"username": "p3_tok", "password": "Password@123"}, format="json")
        self.assertEqual(login.status_code, 200, login.data)
        good = login.data["access"]
        tampered = good[:-6] + ("AAAAAA" if not good.endswith("AAAAAA") else "BBBBBB")
        for bad in ("not-a-token", tampered):
            with self.subTest(token=bad[:12]):
                c = APIClient()
                c.credentials(HTTP_AUTHORIZATION=f"Bearer {bad}")
                self.assertEqual(c.get("/api/auth/me/").status_code, 401)
                self.assertEqual(c.get("/api/users/").status_code, 401)

    def test_expired_access_token_rejected(self):
        token = AccessToken.for_user(self.employee)
        token.set_exp(lifetime=timedelta(seconds=-10))
        expired = str(token)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {expired}")
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)

    def test_session_login_alone_does_not_authenticate_api(self):
        client = Client()
        client.force_login(self.employee)
        response = client.post("/api/users/", {"username": "sessionuser"}, content_type="application/json")
        self.assertEqual(response.status_code, 401)


class MalformedInputPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p3_mal_admin", "administrator", is_superuser=True, is_staff=True)

    def test_invalid_json_body_is_400_with_envelope(self):
        c = client_for(self.admin)
        response = c.post("/api/users/", data="{not json", content_type="application/json")
        self.assertEqual(response.status_code, 400, response.content[:200])
        self.assertIn("detail", response.json())
        self.assertIn("errors", response.json())

    def test_object_level_detail_error_is_clean_string(self):
        # Regression: detail must be the plain message, not a Python repr list.
        r = APIClient().post("/api/auth/login/", {"username": "nope", "password": "whatever123"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["detail"], "Invalid username or password.")

    def test_wrong_types_are_400_not_500(self):
        c = client_for(self.admin)
        cases = [
            ("/api/attendance/records/", {"user_id": self.admin.id, "date": "not-a-date"}),
            ("/api/worklogs/", {"project_id": "abc", "date": "2026-02-03", "hours": "4", "description": "A sufficiently long description."}),
            ("/api/worklogs/", {"project_id": 999999, "date": "2026-02-03", "hours": "xyz", "description": "A sufficiently long description."}),
            ("/api/leaves/", {"leave_type": "full_day", "start_date": 20260203, "end_date": "2026-02-03", "reason": "A sufficiently long reason text."}),
            ("/api/users/", {"username": "p3_typeuser", "email": "p3_typeuser@example.com", "password": "Str0ng@Pass7", "role": "abc"}),
            ("/api/auth/login/", {"username": 12345, "password": "whatever123"}),
        ]
        for url, payload in cases:
            with self.subTest(url=url):
                self.assertEqual(c.post(url, payload, format="json").status_code, 400)

    def test_invalid_ids_are_404_with_envelope(self):
        c = client_for(self.admin)
        for url in (
            "/api/users/999999/", "/api/users/abc/", "/api/roles/999999/",
            "/api/attendance/records/999999/", "/api/attendance/corrections/999999/",
            "/api/leaves/999999/", "/api/leave-balances/999999/",
            "/api/projects/999999/", "/api/worklogs/999999/",
        ):
            with self.subTest(url=url):
                r = c.get(url)
                self.assertEqual(r.status_code, 404, url)
                self.assertIn("detail", r.json())

    def test_invalid_methods_are_405(self):
        c = client_for(self.admin)
        cases = [
            ("post", "/api/permissions/"),
            ("post", "/api/dashboard/summary/"),
            ("post", "/api/leave-balances/"),
            ("delete", "/api/leave-balances/1/"),
            ("put", "/api/attendance/corrections/1/"),
            ("patch", "/api/attendance/corrections/1/"),
            ("put", "/api/leave-balances/current/"),
        ]
        for method, url in cases:
            with self.subTest(method=method, url=url):
                response = getattr(c, method)(url, {}, format="json")
                self.assertEqual(response.status_code, 405, f"{method} {url} -> {response.status_code}")


class UnknownPathPhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p3_404_admin", "administrator", is_superuser=True, is_staff=True)

    def test_unknown_api_path_returns_json_envelope_404(self):
        r = client_for(self.admin).get("/api/does-not-exist/")
        self.assertEqual(r.status_code, 404)
        self.assertIn("detail", r.json())
        self.assertIn("errors", r.json())

    def test_unknown_api_subpath_returns_json_envelope_404(self):
        r = client_for(self.admin).get("/api/users/1/definitely-not-a-route/")
        self.assertEqual(r.status_code, 404)
        self.assertIn("detail", r.json())


class PaginationEnvelopePhase3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p3_pg_admin", "administrator", is_superuser=True, is_staff=True)
        for i in range(25):
            make_user(f"p3_pg_{i:02d}", "employee")

    def test_pagination_envelope_and_page_navigation(self):
        c = client_for(self.admin)
        page1 = c.get("/api/users/?page_size=10&page=1")
        self.assertEqual(page1.status_code, 200)
        for key in ("count", "results", "next", "previous"):
            self.assertIn(key, page1.data)
        self.assertEqual(len(page1.data["results"]), 10)
        self.assertIsNotNone(page1.data["next"])
        self.assertIsNone(page1.data["previous"])
        page2 = c.get("/api/users/?page_size=10&page=2")
        self.assertEqual(len(page2.data["results"]), 10)
        ids1 = {u["id"] for u in page1.data["results"]}
        ids2 = {u["id"] for u in page2.data["results"]}
        self.assertFalse(ids1 & ids2)

    def test_page_size_capped_and_garbage_page_size_falls_back(self):
        c = client_for(self.admin)
        capped = c.get("/api/users/?page_size=9999")
        self.assertEqual(capped.status_code, 200)
        self.assertLessEqual(len(capped.data["results"]), 200)
        fallback = c.get("/api/users/?page_size=abc")
        self.assertEqual(fallback.status_code, 200)
        self.assertEqual(len(fallback.data["results"]), 20)

    def test_page_beyond_last_is_404(self):
        self.assertEqual(client_for(self.admin).get("/api/users/?page=99999").status_code, 404)


class CorsAndHealthPhase3Tests(TestCase):
    def test_health_endpoint_open_and_ok(self):
        r = APIClient().get("/api/health/")
        self.assertEqual(r.status_code, 200)
        payload = r.json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["database"], "ok")

    def test_cors_simple_request_allowed_origin_echoed(self):
        r = APIClient().get("/api/health/", HTTP_ORIGIN="http://127.0.0.1:5173")
        self.assertEqual(r.headers.get("Access-Control-Allow-Origin"), "http://127.0.0.1:5173")

    def test_cors_disallowed_origin_gets_no_allow_header(self):
        r = APIClient().get("/api/health/", HTTP_ORIGIN="https://evil.example.com")
        self.assertNotIn("Access-Control-Allow-Origin", r.headers)

    def test_cors_preflight(self):
        r = APIClient().options(
            "/api/users/",
            HTTP_ORIGIN="http://127.0.0.1:5173",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("Access-Control-Allow-Origin"), "http://127.0.0.1:5173")
        self.assertIn("POST", r.headers.get("Access-Control-Allow-Methods", ""))

    def test_root_path_responds(self):
        self.assertEqual(APIClient().get("/").status_code, 200)

    def test_admin_redirects_to_login(self):
        r = Client().get("/admin/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/admin/login/", r.url)

    def test_trailing_slash_less_post_does_not_create_resource(self):
        admin = make_user("p3_slash_admin", "administrator", is_superuser=True, is_staff=True)
        before = Role.objects.count()
        r = client_for(admin).post("/api/roles", {"name": "No Slash", "slug": "no-slash-role"}, format="json")
        self.assertNotIn(r.status_code, (200, 201))
        self.assertEqual(Role.objects.count(), before)
