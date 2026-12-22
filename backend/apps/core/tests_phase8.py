"""Phase 8 reliability tests: health probe behaviour when the DB is unavailable."""
from unittest.mock import patch

from django.db import connection
from django.test import Client, TestCase


class HealthProbePhase8Tests(TestCase):
    def test_health_returns_503_json_when_database_unavailable(self):
        with patch.object(connection, "cursor", side_effect=Exception("database unavailable")):
            response = Client().get("/api/health/")
        self.assertEqual(response.status_code, 503)
        payload = response.json()
        self.assertEqual(payload["status"], "error")
        self.assertEqual(payload["database"], "unavailable")

    def test_health_returns_200_when_database_available(self):
        response = Client().get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["database"], "ok")
