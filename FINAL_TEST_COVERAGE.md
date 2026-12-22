# Attendly — FINAL TEST COVERAGE  (Phase 10)

No percentage coverage is claimed: coverage.py is not installed in this project and was never available in any phase, so no line/branch percentage exists to report. Coverage below is functional: executed tests per area against the Phase 0 catalogue (TEST_CASES.md, 194 cases TC-AUTH..TC-PROD) and the API inventory (73 method+path rows).

## Totals (final regression, Phase 10)
- Backend automated tests: 305 executed, 305 passed, 0 failed (original 76 + Phase 2 114 + Phase 3 55 + Phase 4 35 + Phase 7 22 + Phase 8 3). Runs on the isolated Django test database via manage.py test.
- Frontend production build: PASS (also the Phase 8 lazy-chunk build).
- Browser journey checks: Phase 5 (all 10 routes, every modal/form family), Phase 6 (E2E-01..09), Phase 10 rerun (user creation→login→profile, clock flow, correction approval, project→assign→worklog, leave approval→balance/on_leave, role denials, logout/redirect) — all critical checks pass; harness-only artifacts documented in each report.
- Live HTTP smoke (Phase 3): 15/15 pass on a throwaway server.
- Load (Phase 8): 10,961 read requests across 5 concurrency levels (0 errors) + 140-op write burst (all 200s) + kill/restart recovery.
- Production probes (Phase 9): 24+ read-only requests across two hostnames + browser login-page load. Authenticated prod flows BLOCKED (see below).

## Coverage by area
| Area | Evidence | Status |
|---|---|---|
| AuthN (login/refresh/logout/expiry/forgery/malformed headers/multi-session/inactive/deleted) | Phase 2 + Phase 4 + Phase 7 tests; Phase 9 unauthenticated prod checks | Covered (automated) |
| AuthZ / RBAC (matrix, IDOR, mass assignment, immediacy, direct-API attacks) | Phase 4 matrix (35 tests) + Phase 6 E2E-07 + Phase 7 probes | Covered (automated + browser) |
| Attendance/breaks/calculation/timezone | Phase 2 service+API+boundary tests; Phase 6 E2E-02/03 browser+DB | Covered |
| Corrections workflow | Phase 2 + Phase 6 E2E-04 (approve+reject, DB linkage) | Covered |
| Leave (quota/balances/extra/overlap/race/accounting) | Phase 2 leave suites + Phase 6 E2E-06 + Phase 8 race re-verification | Covered |
| Projects/assignments/worklogs | Phase 2 + Phase 6 E2E-05 | Covered |
| Users/roles/permissions CRUD | Phase 2/3/4 + browser Phase 5/6/10 | Covered |
| Dashboard | Phase 2 core tests (balance regression BUG-01) + browser loads per role | Covered |
| API negatives (invalid JSON/types/IDs/methods/pagination/CORS) | Phase 3 core module (20 tests) + live prod-mode smoke | Covered |
| Frontend pages/components/forms/modals/navigation | Phase 5 browser journeys (all routes) + Phase 10 rerun | Covered (Chromium only) |
| Performance (load/query counts/bundle) | Phase 8 harness + CaptureQueries + EXPLAIN + browser timing | Covered locally; Postgres/Render load NOT covered |
| Production (live Render) | Phase 9 read-only probes | Partially covered — authenticated flows BLOCKED |

## Blocked / not tested (explicitly not counted as passed)
- Authenticated production smoke (login with real accounts, clock/worklog/leave mutations): BLOCKED — no dedicated prod test accounts; using demo/employee credentials against prod was prohibited by task safety rules.
- Render deployment status, build/runtime logs, restart history: BLOCKED — no API token/dashboard access.
- Prod DB migration state and env values: BLOCKED — no DB/dashboard access (indirect health evidence only).
- Firefox/Safari/WebKit: NOT TESTED — only the in-app Chromium is available in this environment.
- True mobile/tablet device emulation: NOT TESTED — no viewport-emulation tooling exposed; 744px live viewport + CSS breakpoint audit (1200/1024/820/640) only.
- Postgres staging load + Gunicorn topology: NOT TESTED — Windows local staging cannot run Gunicorn (fcntl); SQLite numbers are indicative only.
- Backup/restore, disaster recovery, long-duration soak (>25s levels), accessibility deep audit (axe/Lighthouse full run), email/SMTP flows (do not exist), file-upload attacks (no upload surface exists — verified absent), production load testing (unauthorized).
- Code coverage percentage: NOT MEASURED (tooling unavailable; not installed by design).

## Catalogue traceability
TEST_CASES.md (194 cases) maps to the suites as follows: TC-AUTH/USR/ROLE → tests.py + tests_phase2 + tests_phase4; TC-ATT/BRK/CALC/CORR → attendance tests + tests_phase2/3; TC-LEAVE/LVBAL → leaves suites; TC-PROJ/ASGN/LOG → projects/worklogs suites; TC-DASH → core tests_phase2 (BUG-01 regression); TC-XCUT → core tests_phase3 (envelope/pagination/CORS/health/404) + tests_phase7 (injection/forgery); TC-UI → Phase 5 browser journeys + Phase 10 rerun (manual/automated browser, no JS unit harness exists in the project — package.json has no test script); TC-CONC → Phase 6 E2E-09 parallel races + Phase 8 write burst (single-host SQLite; Postgres races via approval row-lock tests in Phase 2); TC-PROD → Phase 9 read-only probes executed, authenticated items BLOCKED as listed.
