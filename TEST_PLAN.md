# Attendly — TEST PLAN  (Phase 0: Discovery & Test Planning)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System |
| Path | D:\live_production_projects\attendance management system |
| Phase | Phase 0 — Project Discovery and Test Planning (read-only; no application code changed) |
| Date | 2026-12-21 |
| Baseline commit | 73f1e9e on main (working tree clean before and after discovery) |
| Prepared by | Senior QA Architect (discovery only — execution of the catalogue in TEST_CASES.md is a later phase) |
| Companion docs | TEST_CASES.md · TEST_EXECUTION_REPORT.md · docs/API.md · docs/DATABASE_SCHEMA.md · docs/DEPLOY_RENDER.md · README.md |

> Phase 0 rule honoured: no source code modified, no production database touched, no destructive operation run, no secret values reproduced (environment variables are listed by name only).

---

## 1. Purpose, scope and non-goals

### 1.1 Purpose
Produce a verified architecture and business-rule inventory of Attendly as implemented (not as documented), a risk-ranked testing strategy, and positive / negative / boundary / edge-case test cases ready for execution in later phases.

### 1.2 In scope
- Frontend architecture, routes and permission gating.
- Backend architecture, Django apps, models, constraints and relationships.
- Every API endpoint, auth mechanism, role/permission resolution.
- Frontend–backend communication, environment configuration, Render deployment.
- The 12 business features named in the Phase 0 brief, compared requirement-by-requirement against code.
- Unit / integration / browser / multi-user / database / production test strategy, risk classification, execution order and entry/exit criteria.

### 1.3 Non-goals for Phase 0
- Fixing defects (findings are registered, not repaired).
- Mutating the local db.sqlite3 or any production data (backend tests use Django's isolated test database).
- Live production verification, penetration testing, load testing (planned, classified, not executed in this phase).
- UI redesign or new requirements (open questions are listed in §10 for the product owner).

---

## 2. System architecture (as implemented)

### 2.1 Topology

Local: browser -> Vite dev server (127.0.0.1:5173) -> Django/DRF (127.0.0.1:8000/api) -> SQLite backend/db.sqlite3 (default) or PostgreSQL (DB_ENGINE=postgres / docker-compose). Production: one Render Web Service runs Gunicorn; Django serves the built React SPA from frontend/dist and the API under /api on the same origin, backed by Render PostgreSQL. There is no separate frontend host, worker, queue or cache in production.

### 2.2 Frontend (frontend/, Vite 7.3.8 + React 18.3 + react-router-dom 7.18 + axios)

Entry: src/main.jsx mounts BrowserRouter > ToastProvider > AuthProvider > App.
State/auth: AuthContext holds the /auth/me/ user (including the full permission codename list) in memory after login; access/refresh JWTs persist in browser localStorage (keys access, refresh). ToastContext for user feedback. useList/useGet hooks wrap paginated and detail API calls.

Routes (App.jsx; every route except /login sits under RequireAuth + Layout):

| Route | Page | Gate (permission) |
|---|---|---|
| /login | Login.jsx | public; authenticated |
| / (index) | Dashboard.jsx | any signed-in user |
| /attendance | Attendance.jsx | attendance.view_attendance OR view_all_attendance |
| /corrections | Corrections.jsx | attendance.add_attendancecorrection OR review_correction |
| /leave | Leave.jsx | leaves.view_leaverequest |
| /worklogs | WorkLogs.jsx | worklogs.view_worklog |
| /projects | Projects.jsx | projects.view_project |
| /projects/:id | ProjectDetail.jsx | projects.view_project |
| /users | Users.jsx | accounts.view_user OR add_user |
| /roles | Roles.jsx | accounts.manage_roles |
| * | redirect to / | unknown paths |

Layout.jsx builds the sidebar from the same permission checks (NavLink items filtered by can/canAny), groups Users/Roles under Administration, and hosts the Change Password modal (posts /auth/change-password/). ProtectedRoute.jsx: RequirePerm redirects disallowed users to / (navigation hiding is cosmetic only — the API enforces every permission server-side; see §2.5).

Pages (line counts at discovery): Attendance 594, Leave 584, WorkLogs 401, Users 398, Corrections 352, ProjectDetail 328, Dashboard 317, Roles 278, Projects 184, Login 148, plus components Layout, ProjectModal, ProtectedRoute, ui kit and ToastContext. There is no frontend test harness: package.json exposes only dev/build/preview scripts.

### 2.3 Backend (backend/, Django 5.0.9 + DRF 3.15.2 + SimpleJWT 5.3.1)

Local apps: apps.core (cross-cutting: dashboard, permissions helpers, query validation, SQLite-retry, pagination, exception envelope, seed_demo/sync_roles commands), apps.accounts (custom User + Role, auth, users/roles/permissions API), apps.attendance (Attendance + AttendanceCorrection + clock services), apps.leaves (LeaveBalance + LeaveRequest + approval services), apps.projects (Project + ProjectAssignment), apps.worklogs (WorkLog). Plus Django admin at /admin/, and config/urls.py serving /api/health/ (SELECT 1 probe, 503 when DB down) and the SPA fallback (last catch-all route: real files served with immutable caching for hashed assets, extension-less paths fall back to index.html with no-cache, api/admin/static/media prefixes excluded).

Cross-cutting behaviour: DRF default permission IsAuthenticated, filtering/search/ordering backends, PageNumber pagination (page_size default 20, max 200), custom exception handler returning {detail, errors} and mapping SQLite "database is locked" OperationalError to a clean 503. SQLite connections get WAL + busy_timeout 30s at connection_created; write services use a retry_on_db_lock decorator (5 attempts, exponential backoff) outside the transaction, and approvals re-fetch rows with select_for_update().

### 2.4 Data model (9 application models)

| Model (app) | Key fields | Constraints / integrity |
|---|---|---|
| Role (accounts) | name, slug (unique), description, is_system, permissions M2M to auth.Permission | system roles seeded by post_migrate; delete blocked for system roles and by PROTECT while users reference it |
| User (accounts, AUTH_USER_MODEL=accounts.User) | username, unique lower-cased email, unique employee_code (auto EMP####), FK role (PROTECT, nullable), phone, department, designation, date_of_joining, is_active/is_staff/is_superuser | email/username/employee_code uniqueness enforced in serializer (case-insensitive) + DB |
| Attendance (attendance) | FK user (CASCADE), date, check_in, check_out, break_in, break_out, total_work_minutes, total_break_minutes, status (present/half_day/absent/on_leave/holiday), source (auto/manual/correction/leave), note | UNIQUE(user,date); CHECK check_out>=check_in; CHECK break_out>=break_in; indexes (date,status),(user,date); save() always recalculates except on on_leave rows |
| AttendanceCorrection (attendance) | FK user (CASCADE), date, requested_check_in/out, reason, status (pending/approved/rejected), FK reviewed_by (SET_NULL), reviewed_at, review_note, FK attendance (SET_NULL) | UNIQUE(user,date) WHERE status=pending; CHECK out>=in |
| LeaveBalance (leaves) | FK user (CASCADE), year, month (1-12 validators), full_entitlement (default 1), half_entitlement (default 1), adjustment_full_days, adjustment_half_days (signed) | UNIQUE(user,year,month); usage is DERIVED from approved LeaveRequests (month_usage), never a stored counter; full/half_available = entitlement + adjustment − used |
| LeaveRequest (leaves) | FK user (CASCADE), leave_type (full_day/half_day/extra), start/end_date, half_day_period (first/second), days (auto: half=0.5, else inclusive calendar span), reason, status (pending/approved/rejected/cancelled), FK reviewed_by (SET_NULL), reviewed_at, review_note | CHECK end>=start; serializer: span ≤ 90 days, half-day same-day + period required, reason ≥ 10 chars, overlap vs pending/approved rejected, quota checked at request AND re-checked at approval |
| Project (projects) | code (unique, stored upper-case), name, description, client, status (active/on_hold/completed), start/end_date, FK manager (SET_NULL), FK created_by (SET_NULL) | CHECK end>=start via clean/serializer; delete blocked (PROTECT via WorkLog) when work logs exist |
| ProjectAssignment (projects) | FK project (CASCADE), FK user (CASCADE), project_role (default Member), is_active, FK assigned_by (SET_NULL), assigned_on, unassigned_on | UNIQUE(project,user) — one row per member ever; unassign flips is_active (history row retained), reassign reactivates the same row |
| WorkLog (worklogs) | FK user (CASCADE), FK project (PROTECT), date, hours (Decimal 4,2), description | UNIQUE(user,project,date); serializer: future dates rejected, completed projects closed, hours >0 and ≤24 per entry and ≤24 per user/day in total, description ≥10 chars, active assignment or project-manager/manage_worklogs required |

Deleting a user cascades to attendance, corrections, leave balances/requests, assignments and work logs. Reviewers/managers use SET_NULL so history survives. Attendance.calculate(): break_minutes = max(stored total, completed break pair) [legacy totals preserved; see Finding F-06]; work = max(0, check_out−check_in − break); status = present if work ≥ WORK_DAY_MINUTES (default 420), half_day if ≥ HALF_DAY_MINUTES (default 240), else absent; checked-in-only counts present with 0 minutes; on_leave rows are never recalculated.

### 2.5 Authentication and authorisation

Auth: SimpleJWT bearer tokens. POST /api/auth/login/ accepts username OR email (case-insensitive email fallback in LoginSerializer) and returns {access, refresh, user}. Access lifetime env JWT_ACCESS_MINUTES (default 60m), refresh JWT_REFRESH_DAYS (default 7d), rotation ON, blacklist-after-rotation ON, last-login updated. POST /auth/refresh/ (stock TokenRefreshView), POST /auth/logout/ blacklists the presented refresh token (missing token → 400; invalid token → silently 200). GET/PATCH /auth/me/ (PATCH allow-list: first_name, last_name, phone, email). POST /auth/change-password/ verifies current password and Django password validators (min length 8, similarity/common/numeric). There is no login throttling, lockout, CAPTCHA, forgot-password or email flow anywhere in the codebase. Password changes do NOT blacklist existing refresh tokens (see Finding F-08).

Frontend token flow (client.js): request interceptor attaches Bearer access from localStorage; response interceptor on 401 (except the login call itself) performs a single-flight refresh sharing latched refreshPromise, retries the original request once (_retry guard), and on refresh failure clears tokens and hard-redirects to /login. Concurrent 401 bursts collapse into one refresh request.

Permissions (the critical concept): User.get_all_permissions() = union of (1) BASELINE_PERMISSIONS granted to every ACTIVE user regardless of role (own attendance view, correction add/view, own leave view/add/change + balance view, project view, worklog view/add/change/delete), (2) direct user_permissions, (3) group permissions, (4) role M2M permissions; superusers bypass everything; inactive users get nothing; results cached per instance and invalidated on save. has_perm() resolves this directly (Django's ModelBackend cache would ignore the Role M2M). Roles seed via post_migrate ensure_roles(): Administrator = all permissions (re-granted every migrate), Supervisor = view_attendance + view_all_attendance + view correction + review_correction, Project/WorkLog Manager = full project/assignment/worklog set + view_user, Employee = baseline only. sync_roles resets the four system roles to code defaults (custom roles untouched). ViewSets declare per-action require_perm gates plus queryset scoping (self-only unless a view-all/manage permission is held) — defence in depth: hiding a menu item never grants access, and direct API calls are the real test surface.

### 2.6 API endpoint inventory (all under /api/, JWT required except login/refresh/health)

Auth: POST auth/login/ · POST auth/refresh/ · POST auth/logout/ · GET+PATCH auth/me/ · POST auth/change-password/
Accounts: users/ CRUD + POST users/{id}/set-password/ · roles/ CRUD · GET permissions/ (grouped by app)
Attendance: records/ CRUD (create/update/delete need manage_attendance; reads need view_attendance, scoped self unless view_all_attendance) + GET records/today/ + POST records/check-in|check-out|break-in|break-out/ · corrections/ (list/create/delete-own-pending; approve/reject need review_correction) + GET corrections/summary/
Leave: leaves/ CRUD (approve/reject need approve_leave; cancel = DELETE sets status cancelled, own+pending only) · leave-balances/ GET/PATCH (adjustments need manage_leave_balance; list with year+month pre-creates balances for all active users when caller has view_all_leave) + GET leave-balances/current/
Projects: projects/ CRUD + GET projects/{id}/assignments/ + POST projects/{id}/assign|unassign/ + GET projects/{id}/available-users/
WorkLogs: worklogs/ CRUD (own unless view_all_worklogs; modify own or manage_worklogs)
Core: GET dashboard/summary/ (permission-omitted sections) · GET health/
Common list behaviour: filterset fields, ?search=, ?ordering=, ?page/?page_size (max 200); date_from/date_to/month params validated centrally (invalid → 400 with field message) on attendance, corrections, leaves, worklogs.

### 2.7 Configuration and deployment

Backend env (names only; backend/.env present locally, frontend/.env absent — code defaults / same-origin): DJANGO_SECRET_KEY, DJANGO_DEBUG, DJANGO_ALLOWED_HOSTS (+RENDER_EXTERNAL_HOSTNAME auto), DJANGO_TIME_ZONE (default Asia/Kathmandu — drives today(), date filters and naive-datetime interpretation; mismatch historically shifted times by 15m vs Asia/Kolkata), DB_ENGINE / DATABASE_URL / POSTGRES_* (precedence: DATABASE_URL > postgres params > SQLite file), CORS_ALLOWED_ORIGINS (+RENDER_EXTERNAL_URL auto; DEBUG adds localhost any-port regex), CSRF_TRUSTED_ORIGINS derived from HTTPS origins, JWT_ACCESS_MINUTES, JWT_REFRESH_DAYS, and business rules in settings.ATTENDANCE: WORK_DAY_MINUTES=420, HALF_DAY_MINUTES=240, LATE_AFTER=09:30 (informational only — no code path uses it for status), MONTHLY_FULL_LEAVE=1, MONTHLY_HALF_LEAVE=1, MAX_WORKLOG_HOURS=24 (see Finding F-10). Frontend: VITE_API_URL optional — dev default http://127.0.0.1:8000/api, production build default same-origin /api; timestamps sent by the UI use isoFromLocal() with an explicit +05:45-style offset so the backend never guesses the zone; display helpers use the browser locale (tester browser timezone matters — see TC-XCUT).

Render (render.yaml + build.sh + .python-version 3.12.3): single Python web service named matriflow (free plan, autoDeploy) + Render PostgreSQL attendance-db (free plan — render.yaml itself warns free Postgres expires 30 days after creation). Build: pip install, npm ci, frontend build, collectstatic. Start: migrate --noinput then gunicorn (2 workers, 4 threads, timeout 120) on $PORT; healthCheckPath /api/health/; DJANGO_DEBUG=false (secure cookies/HTTPS/HSTS/X-Frame DENY, WhiteNoise compressed-manifest static), RENDER_EXTERNAL_HOSTNAME/URL wired for hosts+CORS, DATABASE_URL injected from the database. Django serves frontend/dist including SPA fallback (config/urls.serve_frontend, path-traversal guarded with is_relative_to). docker-compose.yml provisions only postgres:16-alpine for local development — there is no containerised app service. Known deployment caveat recorded in project skill notes: as of 2026-12-11 the live hostname was attendance-management-system-4t12.onrender.com; obtaining matriflow.onrender.com requires recreating (not renaming) the service — production verification must confirm which URL is authoritative before sign-off (TC-PROD-01).

Background tasks & integrations: none found. No Celery/RQ/Redis, no scheduler/cron, no email/SMTP, no file upload usage (MEDIA configured but unused), no websockets, no third-party APIs, no export/reporting jobs. Management commands: seed_demo (refuses to run on a populated DB unless --reset, which wipes and reseeds 35 users, 5 projects and demo history — local/staging only, never production) and sync_roles.

---

## 3. Business feature inventory vs requirements

Verdict key: MATCH = implemented as required · PARTIAL = implemented with material caveats · MISMATCH = contradicts the brief or the project's own README · UNVERIFIED = needs a live observation in a later phase.

| # | Requirement (Phase 0 brief) | Implementation evidence | Verdict |
|---|---|---|---|
| 1 | User management | UserViewSet CRUD + admin set-password; create requires validated password (min 8 + Django validators), unique case-insensitive username/email/employee_code (auto EMP####), self-delete/self-deactivate/self-role-change blocked, role FK PROTECT | MATCH (protective rules to test: TC-USR) |
| 2 | Roles & permissions | Role model + permission matrix UI (Roles.jsx, /permissions/), per-action ViewSet gates + queryset self-scoping, baseline+direct+group+role union, superuser bypass, post_migrate seeding + sync_roles | MATCH in mechanism; PARTIAL vs documented matrix (baseline grants exceed README role table — Q-03/F-04) |
| 3 | Check-in / check-out | Service-layer clock actions on today's record only; double check-in, check-out-before-check-in, double check-out, check-in while on approved leave all rejected; check-out auto-closes an open break; unique(user,date) + retry-on-lock + select_for_update guard concurrency | MATCH (overnight shifts unsupported — Q-08) |
| 4 | Break start / end | break-in/break-out actions; must be checked in and not checked out; ONE break pair per day — a second break-in after break-out is rejected ("already taken your break today"). README claims multiple breaks accumulating — code contradicts README | MISMATCH vs README; matches the one-pair policy recorded in project decisions (Q-02/F-05) |
| 5 | Daily work logs | CRUD own/scoped; active-assignment (or project-manager / manage_worklogs) required; no future dates; no completed projects; unique(user,project,date); per-entry and per-day ≤24h; description ≥10 chars | MATCH (MAX_WORKLOG_HOURS setting ignored — hardcoded 24, F-10) |
| 6 | Project creation & management | CRUD with unique upper-cased code, client/manager/status/timeline, end≥start, delete blocked when work logs exist (PROTECT → friendly 400) | MATCH |
| 7 | Project assignment | assign/unassign actions + available-users; UNIQUE(project,user) row reactivated on re-assign; unassign retains history row with unassigned_on; inactive/non-existent users rejected | MATCH (404 edge when caller lacks view_all_projects — Q-09) |
| 8 | Supervisor attendance management | Supervisor sees whole team register (view_all_attendance) and reviews corrections, but baseline-only otherwise; manual add/edit requires manage_attendance (Administrator by default) — supervisors cannot hand-create attendance | PARTIAL — correct for corrections, narrower than "supervisor manages attendance" implies (Q-04) |
| 9 | Leave management | Request → pending → approve/reject (approve_leave) / cancel (own pending) lifecycle; overlap (pending+approved) rejected; ≤90 days; reason ≥10 chars; approval writes on_leave Attendance per calendar day | MATCH (weekend/holiday days inside a range are counted and written — Q-05; half-day writes a FULL on_leave day — Q-06) |
| 10 | 1 full + 1 half-day leave per month policy | LeaveBalance defaults 1/1 per (user,year,month) from settings at first use; usage derived from approved requests with correct cross-month splitting; availability checked at request time AND re-checked (row-locked) at approval; extra type bypasses quota entirely | MATCH |
| 11 | Additional leave entry by authorised users | leave_type=extra bypasses quota at request and approval; creating leave FOR another user via API requires approve_leave (serializer _target_user) — but the web form exposes no "for user" picker, so on-behalf entry is API-only today | PARTIAL (UI gap — Q-07) |
| 12 | Missed-attendance requests with supervisor approval | Correction submit (own, reason ≥10 chars, at least one corrected time, no future date, one pending per user/day), supervisor/admin approve or reject with note; approval creates/updates Attendance (source=correction) via row-locked service; owner can cancel own pending request (hard delete) | MATCH (approval over a leave day overwrites leave attendance — Q-10/F-07) |

Supporting features also present: dashboard summary (permission-omitted sections), team register, monthly history, leave-balance adjustments (signed, manage_leave_balance), custom-role creation, profile edit, change-password, health probe, Django admin.

---

## 4. Risk assessment

| Risk class | Area | Why | Test emphasis |
|---|---|---|---|
| CRITICAL | Authentication & session security | JWT login (username or email), refresh rotation/blacklist, logout, password change; no throttling; tokens in localStorage; deactivation must kill access | TC-AUTH complete matrix incl. expired/replayed/blacklisted tokens, inactive user, password-change revocation probe |
| CRITICAL | Permission enforcement (API, not UI) | Every module trusts server-side per-action gates + queryset scoping; baseline-permission model is subtle and exceeds the documented role matrix | TC-ROLE cross-role matrix on every endpoint + UI-gate divergence checks |
| CRITICAL | Attendance accuracy | Status thresholds, break subtraction, check-in-only=present semantics, manual edits, correction approvals feeding payroll-like records | TC-ATT/TC-BRK/TC-CALC boundary minutes (239/240/419/420), timezone cases |
| CRITICAL | Leave quota integrity | 1 full + 1 half per month, cross-month splits, concurrent approvals racing for the last day, adjustments, derived (not stored) usage | TC-LEAVE/TC-LVBAL incl. concurrency and approval-time recheck |
| CRITICAL | Data integrity & concurrency | unique constraints, select_for_update approvals, SQLite lock retry → 503 envelope, cascades/PROTECT/SET_NULL | TC-XCUT/TC-CONC double-submit and parallel-approval probes on an isolated DB copy |
| HIGH | Corrections workflow | Supervisor approval mutates attendance; one-pending rule; double-approval; leave-day collisions | TC-CORR |
| HIGH | Projects / assignments / work logs | Assignment-gated logging, completed-project closure, delete protection, 24h/day cap | TC-PROJ/TC-ASGN/TC-LOG |
| HIGH | Timezone correctness | Asia/Kathmandu business day vs server/browser zones; isoFromLocal offset; near-midnight boundaries | TC-XCUT with server TZ fixed KTM and browser TZ varied |
| HIGH | Deployment (Render single-service) | Build/migrate/start pipeline, free-Postgres expiry warning, SPA fallback, same-origin API, secure-cookie/HSTS posture when DEBUG=false | TC-PROD read-only probes + deploy checklist |
| MEDIUM | Dashboard & reporting numbers | Aggregates mix present+half_day, leave balance sourced from model property without usage attach (suspected defect F-01) | TC-DASH reconcile dashboard vs source endpoints |
| MEDIUM | Input validation & error envelope | {detail, errors} shape, 400/401/403/404 consistency, invalid date/month filters → 400 | TC-XCUT negative corpus |
| MEDIUM | Pagination/search/filter correctness | page/page_size bounds (max 200), ordering, filterset scoping leaks | TC-XCUT |
| LOW | Cosmetic / responsive UI | Toasts, spinners, empty states, mobile sidebar | TC-UI smoke per page/role |
| LOW | Documentation drift | README states 480-minute full day and 64 tests; code defaults 420 and ships 76 tests | Doc-drift noted (F-03); drive fixes from Q&A, not from prose |

---

## 5. Testing strategy by level

Unit (Django TestCase, apps.*.tests): pure calculation and service rules — Attendance.calculate() thresholds/break math, leave month_usage/requested_units cross-month splits, serializer validators, permission union (get_all_permissions), query-param validation. Run fast, deterministic, no HTTP. This is where boundary minutes (239/240/241, 419/420/421) and Feb/leap/month-end leave splits belong. Existing suite already covers much of this (76 tests).

Integration/API (DRF APIClient, force_authenticate or real JWT login): endpoint × role matrices, queryset scoping (self vs team), state transitions (pending→approved→re-approve rejected), overlap/quota rechecks at approval, error codes and envelope shape, pagination/filter/search/ordering, invalid date/month → 400, cascade/protect behaviour. Multi-user scenarios (employee submits, supervisor reviews, admin adjusts) are API-integration tests with several accounts — no browser required.

Browser/manual E2E (later phase; no harness exists today): login/refresh/logout UX, sidebar gating per role, clock buttons enable/disable states, modals/forms incl. field-error surfacing from the {errors} envelope, toast feedback, responsive layout, browser-timezone display of stored times, refresh-interceptor behaviour under token expiry (shorten JWT_ACCESS_MINUTES in the test env). Recommend evaluating Playwright for repeatable flows once P0 cases stabilise; until then execute TC-UI manually per role.

Database verification: assert constraints directly (duplicate inserts fail), derived balances equal sum of approved requests, approval side-effects (Attendance rows created/updated, source/status/note), assignment history flags, correction→attendance linkage (correction.attendance FK), and no orphan/partial writes after rejected double-approvals. Always on an isolated copy or the Django test DB — never the live local db.sqlite3, never production.

Concurrency: parallel check-ins, parallel correction approvals, parallel leave approvals racing for the final quota unit, parallel work-log submissions against the 24h cap — against a COPY of the database (SQLite WAL + retry path expected; Postgres select_for_update path when DB_ENGINE=postgres). Expect exactly-one-wins semantics; losers get 400 or a clean 503, never a 500 or a duplicated row.

Production verification (read-only): health endpoint, SPA serving at root and deep links, login with a production test account if one is sanctioned, DEBUG=false security headers, clock times in Asia/Kathmandu from a UTC server, Render build/deploy logs, and confirmation of the authoritative hostname + database plan/expiry. No data-creating operations in production without explicit written approval.

Security probes (non-destructive): unauthenticated access to every endpoint, tampered/expired/blacklisted tokens, password-spray-lite on login (observe absence of throttling — record, do not attack), privilege-escalation attempts (employee calling approve/set-password/assign endpoints; change_user-only custom role attempting set-password on a superuser), mass-assignment attempts (user_id/status/role fields on self-service endpoints).

---

## 6. Test environments and accounts

| Env | Frontend | Backend | Database | Use for |
|---|---|---|---|---|
| E1 Unit/API automated | n/a | manage.py test | Django test DB (isolated, rolled back) | TC-UNIT/API catalogue (bulk of cases) |
| E2 Local full-stack | Vite 5173 | Django 8000 (DEBUG true) | COPY of db.sqlite3 or fresh migrate + seed_demo (never seed --reset against a valued DB) | Browser/manual TC-UI, timezone probes |
| E3 Postgres parity | Vite or built dist | DB_ENGINE=postgres (docker-compose postgres:16) | throwaway docker volume | Concurrency paths, DATABASE_URL parsing, constraint parity |
| E4 Production (Render) | same-origin dist | Gunicorn DEBUG=false | Render PostgreSQL | Read-only TC-PROD probes only |

Account matrix (create fresh in E1/E2; seed_demo provides admin/supervisor/manager/emp01..emp32 in E2 — use the documented local seed passwords from README/seed_demo, rotate anything real, never commit credentials): Administrator (non-superuser role user AND a superuser variant — they differ), Supervisor, Project/Work-Log Manager, Employee A, Employee B (cross-user probes), Inactive Employee, No-Role user (baseline-only probe), Custom minimal role (e.g. change_user only — set-password escalation probe), plus a second supervisor for double-review probes. Time control: pin server DJANGO_TIME_ZONE=Asia/Kathmandu; where a scenario needs "today +/-", mock apps.core.utils.today / timezone.localdate or seed records on fixed dates relative to the run date — never change the machine clock for the whole suite.

Entry criteria for execution phases: (1) product-owner answers to BLOCKER questions Q-01..Q-03 (§10); (2) isolated DB copy provisioned; (3) account matrix created; (4) baseline suite green (see TEST_EXECUTION_REPORT.md §2).

---

## 7. Execution order

1. AUTH + ROLE matrices (TC-AUTH, TC-ROLE) — nothing else is meaningful until identity/permissions are proven.
2. Attendance calculation unit boundaries (TC-CALC) — pure logic, cheapest defect detection.
3. Clock & break flows (TC-ATT, TC-BRK) API-level, then corrections (TC-CORR).
4. Leave rules & balances (TC-LEAVE, TC-LVBAL) incl. cross-month and approval-recheck.
5. Projects, assignments, work logs (TC-PROJ, TC-ASGN, TC-LOG).
6. Users/roles administration (TC-USR) incl. self-protection and escalation probes.
7. Dashboard/API cross-cutting (TC-DASH, TC-XCUT): pagination, filters, envelope, timezone.
8. Browser/UI pass (TC-UI) per role on E2.
9. Concurrency & DB-integrity probes (TC-CONC) on an isolated copy (E1/E3).
10. Production read-only verification (TC-PROD) last, with the deploy checklist from docs/DEPLOY_RENDER.md.

Regression rule: after any fix, re-run the full Django suite (manage.py test), manage.py check, makemigrations --check --dry-run, and npm run build in frontend/; re-run the failed case plus its neighbours (same workflow, opposite role).

---

## 8. Defect severity and exit criteria (for execution phases)

Severity: S1 Critical — auth bypass, cross-user data leak, quota/attendance corruption, data loss. S2 High — wrong status/balance in common flows, double-approval succeeds, 500s on valid input. S3 Medium — edge-case miscalculation, inconsistent error codes, misleading dashboard numbers. S4 Low — cosmetic/documentation/UI polish.
Exit criteria: all P0 (Critical/High-risk) cases executed with pass or waived-with-rationale; zero open S1/S2; baseline suite (76) still green; frontend builds; production probes (if in scope) pass incl. health + SPA + Kathmandu clock. Phase 0 itself exits when these three documents are accepted and BLOCKER questions are answered — no code changes required for Phase 0 sign-off.

---

## 9. Traceability

Each TEST_CASES.md group maps to source: AUTH→accounts views/serializers + client.js; USR/ROLE→accounts + core.permissions + roles.py; ATT/BRK/CALC/CORR→attendance models/services/views; LEAVE/LVBAL→leaves models/services/serializers; PROJ/ASGN→projects; LOG→worklogs; DASH→core.views; XCUT→query/pagination/exceptions + utils.format; UI→App/Layout/pages; CONC→core.db retry + select_for_update services; PROD→render.yaml/build.sh/config.urls+settings. Existing automated coverage per group is marked in TEST_CASES.md (76 tests: accounts 17, attendance 23, leaves 15, projects 10, worklogs 11).

---

## 10. Missing requirements / unclear business rules register

BLOCKER = must be answered by the product owner before execution-phase sign-off. Findings F-xx are detailed in TEST_EXECUTION_REPORT.md.

| ID | Question / gap | Why it matters | Default assumption until answered |
|---|---|---|---|
| Q-01 (BLOCKER) | Full-day threshold: code default 420 min (7h, settings.ATTENDANCE.WORK_DAY_MINUTES) vs README tables stating 480 (8h) in two places (calculation snippet in README says 420). Which is policy? | Every present/half-day/absent boundary case depends on it | 420 per running code (project decision record); flag README drift as F-03 |
| Q-02 (BLOCKER) | Breaks: one pair per day (code) vs "multiple breaks accumulate" (README). Is a second break a future feature or is one-break policy final? | TC-BRK expectations invert depending on answer | One pair per day per code + decision record (F-05) |
| Q-03 (BLOCKER) | Baseline permissions: every active user (incl. Supervisor and Manager) receives leave/project/worklog self-service perms, so supervisors DO see Leave/Projects/WorkLogs and can file own leave — README matrix says they should not. Intended? | Role-matrix test expectations (TC-ROLE) | Code wins (F-04); update README matrix or baseline list accordingly |
| Q-04 | Supervisor "attendance management": view-all + correction review only, or also manual add/edit (manage_attendance)? | TC-ATT manual-entry expectations per role | Code: Administrator-only manual entry |
| Q-05 | Leave ranges spanning weekends/holidays: calendar days all count and all get on_leave attendance. Any weekend exclusion or holiday calendar planned? (HOLIDAY status exists; no calendar/rules found) | TC-LEAVE span/count expectations | Calendar-day counting as implemented |
| Q-06 | Half-day leave approval writes a FULL on_leave attendance day and blocks check-in that day. Should the other half be workable? | TC-LEAVE/TC-ATT interplay | As implemented (blocked) |
| Q-07 | "Additional leave entry by authorised users": API supports extra leave for another user only with approve_leave; UI has no on-behalf picker. Is UI support expected? | TC-LEAVE coverage split API vs UI | API-only until specified |
| Q-08 | Overnight / cross-midnight shifts: clock services act on today() only; no record spans midnight. Supported business case? | Boundary cases near 00:00 Kathmandu | Unsupported; shifts must fit one calendar day |
| Q-09 | Project assign/available-users actions sit under a queryset that hides unassigned projects from non-view_all users (possible 404 for a custom assign-only role). Intended scoping? | TC-ASGN custom-role case | Probe in execution; do not assume |
| Q-10 | Correction approved for a date that has an approved leave: attendance flips to correction source (leave request/balance unchanged). Intended precedence? | TC-CORR + TC-LEAVE interplay cases | As implemented; confirm |
| Q-11 | checked-in-only = Present with 0 minutes; dashboard "present_days" also counts half_day. Reporting semantics intended? | TC-CALC/TC-DASH | As implemented; label ambiguity noted F-09 |
| Q-12 | Password change / admin reset does not revoke other sessions refresh tokens; login has no throttling. Acceptable risk policy, or hardening required before wider rollout? | TC-AUTH security probes | Record as findings F-08/F-11; no pentest in scope |
| Q-13 | Work-log daily cap source of truth: setting MAX_WORKLOG_HOURS=24 exists but serializer hard-codes 24. Policy or dead setting? | TC-LOG boundary if config changes | Hard-coded 24 (F-10) |
| Q-14 | Authoritative production URL & Postgres plan: service renamed matriflow in render.yaml, but live URL recorded 2026-12-11 was attendance-management-system-4t12.onrender.com; free Postgres expires 30 days after creation. Which URL/plan is live now? | TC-PROD entry criteria | Verify read-only at execution time; never paste DB URL/password in chat or docs |

Also absent (confirm whether wanted): forgot-password/email flows, notifications on approvals, audit trail beyond reviewed_by/notes, CSV/export, overtime and late-marking rules (LATE_AFTER unused), geo/IP restrictions on clock actions, multi-break support, holiday calendar, frontend automated tests.
