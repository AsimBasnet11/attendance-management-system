# Attendly — TEST_EXECUTION_REPORT  (Phase 0 record)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System (D:\live_production_projects\attendance management system) |
| Phase executed | Phase 0 — Discovery & Test Planning (read-only) |
| Date | 2026-12-21 |
| Baseline | git main @ 73f1e9e ("Rename Render web service to matriflow…"); working tree clean at start and finish |
| Code changes | NONE (frontend/dist rebuilt during build verification only — git-ignored output, git status clean afterwards) |
| Database changes | NONE to local/production data (Django test run used its isolated test database, destroyed afterwards) |
| Secrets | None reproduced; env vars listed by name only; demo credentials referenced via README/seed_demo, not copied |

## 1. What was inspected (evidence base)

Full tree inventory (87 source files outside node_modules/.venv/dist/.git). Read in full: backend/config/settings.py + urls.py; all six apps' models, serializers, services (attendance/leaves), views, urls; accounts roles/signals; core permissions/query/db/apps/pagination/exceptions/utils/views; frontend App/main/api client/AuthContext/ProtectedRoute+Layout/utils.format/hooks/index.html/package.json/vite.config; render.yaml, build.sh, docker-compose.yml, .python-version, README.md, .gitignore; headings of docs/API.md, DATABASE_SCHEMA.md, ER_DIAGRAM.md, DEPLOY_RENDER.md. Searched codebase-wide for background jobs/integrations (Celery/Redis/cron/SMTP/storage/websockets — none found), all frontend API call sites, all existing test names, and env-key names in backend/.env vs backend/.env.example (identical key sets, 19 keys; frontend/.env absent locally, .env.example correctly documents VITE_API_URL as optional). Page-level logic spot-checked in Attendance.jsx, Leave.jsx, Dashboard.jsx (clock buttons, canManage gates, extra-leave notice, adjustment modal).

Codebase size at discovery: ~4,078 Python lines (excl. migrations/venv), frontend pages 148–594 lines each. Backend apps: core, accounts, attendance, leaves, projects, worklogs; 5 initial migrations (one per app); models: 9 application models (§2.4 of TEST_PLAN).

## 2. Baseline verification runs (Phase 0 execution evidence)

| # | Command (workdir) | Result |
|---|---|---|
| B-01 | backend: .venv python manage.py check | PASS — "System check identified no issues (0 silenced)", exit 0 |
| B-02 | backend: manage.py makemigrations --check --dry-run | PASS — "No changes detected", exit 0 (no migration drift) |
| B-03 | backend: manage.py test -v 1 | PASS — Found 76 tests, Ran 76 tests in 23.5s, OK, exit 0. Breakdown: accounts 17 (auth 7 incl. login/email/bad-password/me/change-password, baseline perms 3, user mgmt 7), attendance 23 (calculation 6, API 10, corrections 7), leaves 15 (balances 2, workflow 13), projects 10 (access 4, create 3, assign 2, delete-protect 1), worklogs 11. Expected 400/401/403 log lines during negative tests are suite-internal. |
| B-04 | frontend: npm run build | PASS — vite v7.3.8, 1651 modules transformed, built in ~3.2s (dist: index 0.46 kB, CSS 42 kB, JS 372 kB / gzip 112 kB), exit 0 |
| B-05 | git status --short (before and after) | CLEAN both times (no source file modified by this phase) |

README claims "64 backend tests" and "480-minute full day" — both stale vs the running baseline (76 tests; WORK_DAY_MINUTES default 420). Recorded as documentation drift F-03, not a test failure.

## 3. What was NOT executed in Phase 0 (by design)

- No browser/manual E2E (no frontend test harness exists; TC-UI catalogue ready for Phase execution on env E2).
- No multi-user live walkthroughs against running servers (covered statically + by the existing APIClient suite; catalogue TC-ROLE-02 etc. ready).
- No concurrency/load probes (TC-CONC needs an isolated DB copy).
- No production probes (TC-PROD is read-only and scheduled last; live URL authoritative value is itself an open question Q-14).
- No code fixes. Findings below require owner decisions (§5) before repair work is scoped.

## 4. Findings register (discovery defects & discrepancies — severity per TEST_PLAN §8)

| ID | Sev | Finding | Evidence |
|---|---|---|---|
| F-01 | S2 suspected | Dashboard leave balance likely WRONG after approved leave: DashboardSummaryView reads LeaveBalance.full_available/half_available (model properties subtracting full_days_used) but never calls attach_usage(), so the class-level defaults full_days_used=half_days_used=0 are used — dashboard overstates availability while /leave-balances/current/ (serializer attaches usage) is correct. | backend/apps/core/views.py (DashboardSummaryView) vs leaves/models.py properties + class attrs + leaves/serializers.py to_representation. Test: TC-DASH-03 |
| F-02 | — | (Reserved — numbering kept stable with TEST_PLAN cross-refs.) | — |
| F-03 | S4 | Documentation drift: README work-day 480min (two tables) vs code default 420 (settings + README snippet says 420); README test count 64 vs actual 76; README "multiple breaks accumulate" vs one-pair code (see F-05). | README.md vs config/settings.py ATTENDANCE, attendance/services.break_in |
| F-04 | S2 (policy) | Baseline-permission surprise: every active user incl. Supervisor/Manager gets leave/project/worklog self-service perms, so the README role matrix (Supervisor: no leave/projects) does not match runtime. Supervisor can file own leave, see assigned projects, own work logs; can still NOT approve leave or manage users. | accounts/roles.py BASELINE_PERMISSIONS + accounts/models.get_all_permissions; projects/tests supervisor-assigned case. Q-03/TC-ROLE-03 |
| F-05 | S3 | Break policy: exactly ONE break pair/day enforced in service; second break after break-out rejected. Attendance.calculate uses max(stored_total, pair) preserving legacy accumulated totals — correct for migration safety, confusing vs README. | attendance/services.break_in/break_out/check_out; models.Attendance.calculate. Q-02/TC-BRK-06 |
| F-06 | S2 suspected | Manual break edits are monotonic: calculate() takes max(total_break_minutes, pair_minutes), so an admin shortening/removing a recorded break pair cannot reduce total_break_minutes — work minutes stay understated. | attendance/models.calculate. TC-ATT-12 (probe before prioritising fix) |
| F-07 | S3 | Leave-approval side effects: writes on_leave Attendance for every calendar day (weekends included); previous times on that day are retained (update_or_create defaults touch only status/source/note); half-day leave writes a full on_leave day and blocks check-in. Correction approval over a leave day flips source to correction while the approved leave+balance remain. | leaves/services.approve_leave; attendance/services.approve_correction. Q-05/Q-06/Q-10 |
| F-08 | S3 | Session hygiene: change-password and admin set-password do not blacklist existing refresh tokens — other sessions survive a password change until refresh expiry (7d default). | accounts/serializers.ChangePasswordSerializer.save; views.UserViewSet.set_password. TC-AUTH-16 |
| F-09 | S4 | Reporting semantics: checked-in-only counts Present (0 minutes); dashboard present_days counts present+half_day. Labels invite misreading. | attendance/models.calculate; core/views month_agg. Q-11 |
| F-10 | S4 | MAX_WORKLOG_HOURS=24 setting exists but worklog serializer hard-codes Decimal 24 — changing the env var alone would silently do nothing. | config/settings.ATTENDANCE vs worklogs/serializers.validate_hours/validate. Q-13 |
| F-11 | S3 | Login hardening absent: no throttling/lockout; inactive-user login surfaces generic invalid-credentials (is_active branch in LoginSerializer unreachable via authenticate()). | accounts/serializers.LoginSerializer; settings REST_FRAMEWORK (no throttle classes). TC-AUTH-05/18 |
| F-12 | S1 suspected | Privilege-escalation surface to probe: POST /users/{id}/set-password/ requires only accounts.change_user — a custom role granted change_user alone could reset ANY user's password incl. a superuser's. Verify in execution before treating as confirmed. | accounts/views.UserViewSet.get_permissions + set_password. TC-USR-11 |
| F-13 | S3 | System-role editability: Administrator role permissions can be edited down via API (only is_system delete is blocked); non-superuser admins then lose rights until next migrate/sync_roles re-grants all. | accounts/views.RoleViewSet; roles.ensure_roles (post_migrate). TC-ROLE-07 |

Positive assurance notes (verified in code + covered by suite): approval services re-check quota/state under select_for_update with retry-on-lock; invalid date/month filters return structured 400s; error envelope {detail, errors} is uniform incl. clean-503 on exhausted SQLite locks; SPA fallback is path-traversal guarded; secrets are env-driven (Render generates DJANGO_SECRET_KEY, DATABASE_URL injected); no background-job or integration surface exists to leak data through; seed_demo refuses populated DBs without --reset.

## 5. Coverage gap summary (catalogue vs existing automation)

Catalogue size: 194 cases across 17 groups (AUTH 18, USR 14, ROLE 12, ATT 18, BRK 8, CALC 12, CORR 15, LEAVE 18, LVBAL 10, PROJ 8, ASGN 8, LOG 12, DASH 6, XCUT 11, UI 11, CONC 6, PROD 7 — see TEST_CASES.md, the authoritative list). Existing automation: 76 Django tests concentrated in calculation, clock, corrections, leave workflow, project access and work-log validation (all green, B-03). Largest uncovered areas: dashboard correctness (TC-DASH — incl. suspected F-01), token lifecycle beyond login (TC-AUTH-10..17), cross-role endpoint matrix completeness (TC-ROLE-02), concurrency (TC-CONC), all browser behaviour (TC-UI), all production behaviour (TC-PROD), and the F-06/F-12 probes. No frontend tests exist (package.json has no test script) — a harness decision (Playwright vs manual) is needed before TC-UI can be automated.

## 6. Readiness & recommended next step

Phase 0 exit criteria (TEST_PLAN §8) are met subject to product-owner answers: BLOCKERS Q-01 (420 vs 480), Q-02 (one vs multiple breaks), Q-03 (baseline vs README matrix); plus Q-14 (authoritative prod URL/DB plan) before any TC-PROD work. Recommended Phase 1: provision isolated DB copy + account matrix (TEST_PLAN §6), execute in TEST_PLAN §7 order starting TC-AUTH/TC-ROLE/TC-CALC, and convert F-01/F-06/F-12 probes into failing tests first so fixes (in a later phase, out of Phase 0 scope) are verifiable. No application code was changed during this phase; the only writes were this report, TEST_PLAN.md and TEST_CASES.md at the project root, plus the git-ignored frontend build output from B-04.
