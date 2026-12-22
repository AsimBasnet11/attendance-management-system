# Attendly — BACKEND TEST EXECUTION REPORT  (Phase 2)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System (D:\live_production_projects\attendance management system) |
| Phase executed | Phase 2 — Django Backend Unit Testing |
| Date | 2026-12-21 |
| Framework | Django built-in test runner (unittest/Django TestCase + DRF APIClient) — the framework the project already uses; pytest/coverage are not installed and were not added |
| Test database | Django isolated test database (in-memory/shared-cache SQLite test DB created and destroyed by the runner). Production and local db.sqlite3 were never touched. |
| Companion docs | TEST_PLAN.md · TEST_CASES.md (TC-AUTH..TC-LOG catalogue) · STATIC_ANALYSIS_REPORT.md (SA register) · BUG_REPORT.md (bugs confirmed and fixed in this phase) |

## 1. Summary

114 new backend tests were written in six new modules (one per app), executed against the existing 76-test suite, and the complete backend suite now passes: 190 tests OK. Seven genuine product bugs were confirmed by failing tests first (each written to the correct expected behaviour, observed failing, then fixed) — see BUG_REPORT.md BUG-01..BUG-07. Three initial failures were defects in the new tests themselves and were corrected transparently (listed in §5). No test was marked passed without execution; there are zero unresolved test failures (§6).

Final verification (this phase, after fixes):
- Full suite: manage.py test → Ran 190 tests in 68.7s, OK, exit 0 (76 pre-existing + 114 new).
- manage.py check → no issues. makemigrations --check --dry-run → no changes detected (fixes required no migrations).
- Frontend build (Users.jsx gate touch): npm run build → OK, exit 0.
- Coverage: NOT AVAILABLE — coverage.py is not installed in backend/.venv and is not in requirements.txt; no coverage percentage is claimed. Recommendation: add coverage as a dev-only dependency in a separate change if a coverage gate is wanted (SA-29 family).

## 2. New test files

| File | Tests | Covers (brief §) |
|---|---|---|
| backend/apps/accounts/tests_phase2.py | 34 | User creation/required fields/weak+duplicate/invalid role (§1), updates/deletion/deactivation/self-protection (§1), role assignment incl. no-role baseline (§1), password set/change + revocation, token rotation/logout (auth support) |
| backend/apps/attendance/tests_phase2.py | 29 | Check-in/out service+API flows, invalid sequences (§2), breaks incl. duplicate/never-started/multi-break rejection and durations (§3), calculation boundaries 239/240/419/420 + flooring (§2/§3), timezone near-midnight + explicit-offset wall clock (§2), manual entries, corrections incl. duplicate-pending/cancel/resubmit/summary (§7) |
| backend/apps/worklogs/tests_phase2.py | 15 | Create/update/delete, empty/short description, zero/negative/over-24h and exact-24h boundaries, future + duplicate-on-update, ownership and manager/malformed-user_id cases (§4) |
| backend/apps/projects/tests_phase2.py | 14 | Create/update (incl. duplicate code, bad dates, inactive manager), delete-with-cascade, assign/unassign/reactivate-same-row, duplicate assignment idempotence, unauthorized assignment (§5) |
| backend/apps/leaves/tests_phase2.py | 16 | Full/half/extra leaves, allowance/balance derivation, cross-month + Dec→Jan splits, 90-day and reason-length boundaries, leap day, overlap touching endpoints, pending-vs-approved quota, cancel/reject/re-approve state machine, invalid ranges/month (§6) |
| backend/apps/core/tests_phase2.py | 6 | Dashboard balance reconciliation (BUG-01 regression), permission-omitted sections per role, month aggregates, unauthenticated rejection |
| Total new | 114 | (Original suites untouched except two dead-import removals from Phase 1.) |

Test-quality techniques applied: Django TestCase transaction isolation (each test rolls back; setUpTestData fixtures shared read-only per class), APIClient with force_authenticate for business flows and real /auth/login/ JWT calls for auth/token flows, service-layer calls with injected timestamps for deterministic durations, unittest.mock.patch on apps.attendance.services.today for the near-midnight business-date case, subTest matrices for boundary sweeps, and direct ORM assertions (row counts, statuses, totals, FK linkage) after API operations throughout. No external services exist in this codebase (no email/storage/HTTP clients), so no network mocking was required; the only substituted boundary is the clock/date source. Boundary values exercised include minutes 239/240/419/420/421, 90 vs 91 leave days, 9 vs 10 reason characters, 0/24.00/24.01 worklog hours, exact-24h two-project totals, month 13, year-rollover balances, and leap-day half leave.

## 3. Coverage by brief module

1. User management — creation (success, missing password/email/username, weak passwords short/numeric/common, case-insensitive duplicate username/email-code, invalid email, nonexistent role), updates (admin profile+role change; employee/manager forbidden), deletion/deactivation (admin delete cascades row removal; self-delete/deactivate/role-change blocked; deactivated login refused and pre-existing access token returns 401), role assignment (supervisor assignment reflected; no-role user keeps baseline only).
2. Attendance — service-level full-day flow with exact durations, API break-out/check-out without prerequisites → 400, duplicate check-in (pre-existing + service), check-out without check-in, break after check-out, check-in on approved-leave day, missing-record today endpoint (null before, record after), manual future/checkout-before-checkin rejection, timezone: KTM near-midnight business date and +05:45 offset wall-clock preservation.
3. Breaks — start/end happy paths with minute accounting, duplicate start (open and completed), end-without-start, second break same day rejected (one-pair policy confirmed as implemented), auto-close at check-out (pre-existing), duration math incl. break-longer-than-span floor and manual-pair vs legacy-total precedence.
4. Work logs — create/update/delete happy paths, empty payload, 9-char description rejected vs 10 accepted, future-date create (pre-existing) and update, duplicate on create (pre-existing) and on update, ownership (other-user delete hidden/forbidden, manager delete allowed, employee user_id spoof ignored, manager create-for-employee), restrictions (unassigned, completed, >24h entry/total, update-after-unassign rejected as implemented).
5. Projects — create/update incl. duplicate-code-on-update, end-before-start, inactive manager; delete without logs cascades assignments (with-logs protection pre-existing); assign (success, nonexistent, inactive), duplicate assignment returns 200 on the single existing row with role updated, unauthorized (employee/supervisor 403), unassign non-member 400, unassign→reassign reactivates the same row id.
6. Leave — full-day approval side-effects (pre-existing), half-day period/leap-day, extra leave quota exemption, allowance derivation (entitlement+adjustment−derived usage), cross-month and Dec→Jan usage splits, invalid ranges (end<start, >90d), reason boundary, duplicate/overlap incl. touching endpoints and cancel-frees-dates, approval/rejection state machine (double/reverse transitions 400; quota rechecked at approval so two pendings cannot both consume the last unit), invalid month → 400 for privileged and unprivileged callers (after BUG-07 fix).
7. Missed attendance — submit (full and single-time variants), duplicate pending rejection (pre-existing + resubmit-after-reject/cancel here), supervisor approve (creates/updates attendance, source=correction, totals recomputed) and reject (no attendance change), invalid data (no times, short reason, future date, out<in — pre-existing validations re-covered by suite), unauthorized approval (employee/manager 403), cancel rules, summary scoping.

## 4. Execution log

| Run | Command/scope | Result |
|---|---|---|
| R1 | manage.py test (accounts+attendance phase2, first pass) | 63 tests, FAILED (failures=6, errors=1) — included expected bug confirmations (SA-07 family in attendance: break shortening) plus one wrong test expectation (correction check-in-only approval — behaviour is correct, test corrected) |
| R2 | manage.py test (all six phase2 modules, first full pass) | 114 tests, FAILED (failures=10, errors=1) — headers: SA-07 dashboard balance, SA-08 break shortening, SA-09 set-password escalation, SA-11 role slug, SA-12 adjustment bounds, SA-27 refresh revocation ×2, invalid-month balances handling, plus 1 worklog delete-expectation pin (404 scoping vs 403) and test-side errors in role-in-use fixture and dashboard-null assertion (see §5) |
| R3 | Targeted re-run of the break-shortening test after serializer-level fix | OK (1 test) |
| R4 | manage.py test (complete backend suite) | Ran 190 tests in 68.7s — OK, exit 0 |
| R5 | manage.py check; makemigrations --check --dry-run; npm run build | All exit 0 (no issues; no migration changes; build OK) |

Expected-noise note: the runner logs lines such as "Bad Request: /api/..." and "Forbidden: ..." during negative-path tests; these are Django request logs from asserted 4xx responses, not failures.

## 5. Test defects found and corrected during Phase 2 (not product bugs)

- Correction check-in-only approval: initial test expected approval without an existing record to fail. Code intent (and correct behaviour) is the opposite: a requested check-in alone creates the attendance record on approval (the guard only fires when neither existing check-in nor requested check-in exists). Test corrected to assert creation (present, 0 minutes).
- Role-in-use fixture: misused make_user(role=...) causing a duplicate-kwarg TypeError (the R2 error). Fixture corrected to assign the role after creation.
- Dashboard null-balance test: contained a bogus assertFalse on ensure_balance.__wrapped__ from drafting. Removed; the real assertion (my_leave_balance is null with no balance row) passes as implemented.
- Worklog cross-user delete: initial expectation 403; actual is 404 because other users' logs are filtered out by queryset scoping before object lookup (manager sees and deletes → 204, also asserted). Test now pins 403-or-404 with the scoping comment — the security property (never deleted, never leaked) holds either way.

## 6. Unresolved failures

Unresolved TEST failures: none — 190/190 executed tests pass.

Open issues deliberately not fixed in Phase 2 (require owner/policy decisions or separate changes; full register in STATIC_ANALYSIS_REPORT.md): SA-05 Django 5.0 EOL upgrade (High); SA-06 secret/DEBUG defaults hardening; SA-10 employee-code concurrent-creation race (needs a concurrency test on an isolated DB copy — unit scope here cannot reproduce it deterministically); SA-13 DB check constraints (needs migration); SA-14 balances-list GET side-effect (pre-creation sweep — behaviour retained, only its validation was fixed under BUG-07); SA-15 balance N+1; SA-16 response-envelope inconsistency; SA-17 duplication; SA-18 dead settings (LATE_AFTER unused, MAX_WORKLOG_HOURS still hard-coded as 24 in the serializer — the 24h behaviour is pinned by tests either way); SA-19 AuthContext token clearing on transient errors; SA-20 correction hard-delete vs leave soft-cancel (needs migration); SA-21 dead frontend exports; SA-22 modal focus; SA-23 env documentation; SA-24 media dead config; SA-25 HSTS preload; SA-26 README drift pending Q-01..Q-03 answers; SA-28 localStorage tokens; SA-29 lint/type gates (coverage tooling decision rides along here); SA-30 logout-200 documentation. Plus Phase 0 open questions Q-01..Q-14 (420-vs-480, break policy, baseline matrix, weekend counting, half-day attendance semantics, overnight shifts, prod URL/DB plan) — tests currently pin the implemented behaviour for each.

Behaviours pinned as-is by new tests (confirm with owner in Phase 3 review): weekend days inside leave ranges count and become on_leave attendance; half-day leave marks the whole attendance day on_leave and blocks check-in; checked-in-only counts Present with 0 minutes; one break pair per day; updating a worklog after unassignment is rejected; legacy accumulated break totals survive manual pair edits that do not touch the pair (SA-08 fix resets only on explicit pair edits).

## 7. How to run

From backend/: .venv python manage.py test (full suite, 190 tests) or per module, e.g. manage.py test apps.attendance.tests_phase2. Filtered single tests verified during fixes (e.g. CalculationBoundaryPhase2Tests.test_manual_edit_shortening_break_reduces_break_total). The runner creates and destroys its own test database; no seed or local data is needed or touched.
