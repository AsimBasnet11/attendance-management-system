"""Phase 8 regression tests: leave-balance list must not N+1 (SA-15)."""
from datetime import date

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.core.testutils import make_user
from apps.leaves.models import LeaveBalance, LeaveRequest
from apps.leaves.services import ensure_balance


class BalanceListQueryCountPhase8Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("p8_bal_admin", "administrator")
        cls.users = []
        for i in range(8):
            u = make_user(f"p8_bal_{i}", "employee")
            cls.users.append(u)
            ensure_balance(u, 2026, 12)
            LeaveRequest.objects.create(
                user=u, leave_type="full_day", start_date=date(2026, 12, 5),
                end_date=date(2026, 12, 5), reason="Approved leave for query count test.",
                status="approved",
            )

    def test_balances_list_query_count_is_bounded(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        with CaptureQueriesContext(connection) as ctx:
            r = client.get("/api/leave-balances/?year=2026&month=12&page_size=100")
        self.assertEqual(r.status_code, 200, r.data)
        mine = [b for b in r.data["results"] if b["user"]["id"] in {u.id for u in self.users}]
        self.assertEqual(len(mine), 8)
        # Values still derived correctly from approved requests.
        self.assertTrue(all(b["full_days_used"] == 1 and b["full_available"] == 0 for b in mine))
        self.assertLess(len(ctx.captured_queries), 25, f"queries={len(ctx.captured_queries)}")
