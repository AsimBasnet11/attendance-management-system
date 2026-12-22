# Attendly — STATIC ANALYSIS REPORT  (Phase 1)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System (D:\live_production_projects\attendance management system) |
| Phase executed | Phase 1 — Static Analysis and Configuration Testing (nothing deployed) |
| Date | 2026-12-21 |
| Code baseline | git main @ 73f1e9e, plus Phase 1 low-risk fixes listed in §6 (17 files, +38/−39 lines). Phase 0 documents TEST_PLAN.md / TEST_CASES.md / TEST_EXECUTION_REPORT.md remain untracked new files. |
| Inputs | Phase 0 discovery (TEST_PLAN.md, TEST_CASES.md, TEST_EXECUTION_REPORT.md F-01..F-13) |
| Secrets | No secret values printed. Demo credentials found in source are described, never reproduced. Deployment check with DEBUG=false used an invented dummy secret and is flagged as an artefact where relevant. |

## 1. Executive summary

Static analysis covered all frontend source (React components, routing, API layer, state, forms, loading/error handling), all backend apps (models, viewsets, serializers, URLs, middleware, auth/permissions, services, exceptions), and all configuration (dependencies, env vars, CORS/CSRF/hosts, database, static/media, Render build/start, production DEBUG posture).

Headline results:
- One HIGH issue in the shipped frontend — hard-coded demo credentials rendered on the login page and embedded in the production JS bundle — **fixed in this phase** (dev-only gate; verified absent from a fresh production build).
- One MEDIUM defect class — unguarded int() conversion of user_id on two update endpoints turning malformed input into a 500 — **fixed** and dynamically verified.
- Dead imports removed on both sides (5 frontend, 13 backend import removals); AST re-scan is clean except one intentional noqa.
- No broken imports/references (production build resolves all 1,651 modules), no missing installed dependencies (npm ls clean, pip check clean), npm audit reports 0 vulnerabilities, no console.*, debugger, TODO/FIXME, or dangerouslySetInnerHTML anywhere in source.
- The largest residual risk is dependency lifecycle: Django 5.0.9 is end-of-life (SA-05, HIGH, open — needs a planned upgrade, not a Phase 1 hot-swap).
- No lint or type-check tooling is configured on either side (SA-29) — analysis used Django checks, the production build, compileall, npm/pip audits, and a custom AST/text unused-import scan instead. Nothing was installed.

Severity tally (register §7): 30 issues total — 4 FIXED in Phase 1 (1 High, 1 Medium, 2 Low), 26 OPEN (1 High, 8 Medium, 16 Low, 1 Info). Zero Critical open.

Readiness decision: **CONDITIONAL GO for Phase 2 dynamic testing** — see §9.

## 2. Method and tooling executed

| Check | Command / method | Result |
|---|---|---|
| Django system check | backend manage.py check | PASS — no issues |
| Django deployment check (local env) | manage.py check --deploy | 6 warnings, all expected while DJANGO_DEBUG=true locally: W004/W008 (HSTS/SSL redirect, enabled only in the non-DEBUG branch), W009 (short/known dev secret), W012/W016 (secure cookies, non-DEBUG branch), W018 (DEBUG on). In a production-shaped environment these resolve — see next row. |
| Django deployment check (DEBUG=false, dummy secret, example host) | env DJANGO_DEBUG=false manage.py check --deploy | 2 warnings: W009 is an artefact of the invented dummy secret (Render generates a long random DJANGO_SECRET_KEY, render.yaml generateValue) — not a production finding; W021 HSTS-preload advisory = SA-25. All cookie/SSL/HSTS/DEBUG warnings clear in this mode, confirming the production branch of settings.py. |
| Migration drift | manage.py makemigrations --check --dry-run | PASS — no changes detected |
| Python syntax | compileall apps config | PASS |
| Backend regression (post-fix) | manage.py test | PASS — 76 tests OK (run twice post-fix: full suite clean exit 0) |
| Frontend build | npm run build (vite 7.3.8) | PASS — 1,651 modules, ~5s, exit 0 (pre- and post-fix) |
| Bundle secret scan | rg over frontend/dist for the demo admin credential string and demo UI text | Pre-fix: PRESENT in built JS. Post-fix: ABSENT (both credential string and demo UI text) |
| JS dependency audit | npm audit (frontend/) | 0 vulnerabilities (full audit incl. dev deps) |
| JS dependency integrity | npm ls --depth=0 | Clean — react 18.3.1, react-dom 18.3.1, react-router-dom 7.18.7, axios 1.22.0 (lockfile within ^1.7.7 spec), lucide-react 0.441.0, vite 7.3.8, @vitejs/plugin-react 4.7.0 (lockfile resolves the ^4.3.1 spec to 4.7.0, matching the recorded project decision) |
| Python dependency integrity | pip check (backend venv) | No broken requirements found |
| Lint (frontend) | package.json scripts + node_modules/.bin inventory | NOT CONFIGURED — scripts are only dev/build/preview; no eslint/prettier/tsc binaries or configs exist. npm run lint would fail with missing script. |
| Type check (frontend) | tsconfig / typescript inventory | NOT CONFIGURED — plain JS/JSX, no TypeScript dependency |
| Lint/type (backend) | importlib spec check in venv | NOT INSTALLED — pyflakes, flake8, ruff, pylint, mypy, bandit all absent. Substituted with a stdlib AST unused-import scan (temp script outside the repo) plus targeted rg pattern searches. |
| Static URL verification | manage.py shell staticfiles_storage.url(admin css) | Returns /static/... absolute — STATIC_URL concern DISPROVEN (checked OK, §8) |
| Env-var inventory | scripted scan of settings.py getenv/env_bool/env_int + frontend import.meta.env vs both .env.example files | All example keys referenced in code; 7 code-only names are platform-injected or undocumented (SA-23) |
| Tracked-secret check | git ls-files filtered for .env / db / pem / credentials | None tracked; .gitignore covers .env, *.sqlite3, .venv, node_modules, dist |

Not run in Phase 1 (by scope): browser/E2E testing, live-server behaviour, concurrency/load, penetration testing, production probes, any deployment. No packages installed, no dependencies added or changed.

## 3. Frontend analysis (summary)

Structure/routing (App.jsx, Layout.jsx, ProtectedRoute.jsx): clean layered design — pages / components (Layout, ProjectModal, ProtectedRoute, ui kit) / context (Auth, Toast) / api / hooks / utils. Routes and sidebar both gate on the same permission codenames (duplicated lists — SA-17). RequireAuth shows a full-screen loader while /auth/me/ resolves; RequirePerm redirects to / when denied (cosmetic gate; API enforces). Unknown paths redirect to /. No broken references: production build proves every import resolves; views, components and hooks are all reachable (no orphan page components).

API layer (src/api/client.js): single axios instance; base URL from VITE_API_URL with dev/prod fallbacks; request interceptor attaches the localStorage access token; response interceptor performs single-flight refresh on 401 (excluding the login call), retries once, and hard-redirects to /login when refresh fails. Error shaping helpers getErrorMessage()/fieldErrors() match the backend {detail, errors} envelope and are used consistently by pages (fields-first, form-level fallback). Residual risks recorded as SA-19 (loadMe clears tokens on any error) and SA-28 (localStorage token storage).

State management: AuthContext (user + permissions, login/logout/refreshUser/can/canAny), ToastContext (auto-dismiss 4.2s), useList/useGet hooks (loading/results/count/error + reload). No global store beyond context — appropriate for this size. useList stringifies params for memoised reloads (key-order stable as constructed in callers). The Attendance clock interval (1s) cleans up correctly; Modal registers Escape + body-class cleanup correctly; Layout menu closes on route change and outside click. Toast timeouts are not cleared on unmount, but the provider is root-mounted for the app lifetime — negligible (noted, no issue raised).

Forms/validation: HTML required/minLength/type attributes (60 required-attr occurrences) plus server field-error mapping on every modal form; client-only checks exist where they belong (change-password confirmation in Layout, half-day end-date syncing in Leave, missing-time guard in Attendance corrections). No validation schema library (zod/yup absent) — the API remains the source of truth, which is correct, but client/server rule duplication (reason ≥10 chars, 90-day cap) can drift (SA-18).

Loading/empty/error states: consistent Spinner-in-button, FullScreenLoader for auth boot, EmptyState component, and per-list error banners with retry on Dashboard. Pages guard nullable API data (e.g. Dashboard data || {} with per-section fallbacks; (project.assignments || []) before slicing/avatar rendering). Mapped lists carry key props throughout (spot-verified across pages/components). No console.* calls, no debugger, no TODO/FIXME in frontend source.

Runtime-error candidates found statically: formatters assume well-formed YYYY-MM-DD/HH:mm inputs from controlled date/time inputs (isoFromLocal returns null on NaN rather than throwing — safe); Pagination divides by a caller-supplied pageSize (all callers pass 15/20 constants — safe today, fragile if reused with 0); interceptor assumes error.config.url exists on 401s (true for all internal api calls). None rose to confirmed defects; Phase 2 UI execution should still probe empty-database states (first-run with zero projects/users) under TC-UI-01..11.

Dead code: 5 unused imports (fixed, SA-03) and 6 exported-but-unreferenced-elsewhere utilities (SA-21, left in place deliberately).

## 4. Backend analysis (summary)

Models: 9 application models with sound constraints (unique user+date attendance, partial-unique pending correction, unique balance per user-month, unique project+user assignment, unique worklog per user/project/day, CHECKs on time ordering and leave ranges). save()-time recalculation for Attendance/LeaveRequest days is consistent. Gaps: no DB-level checks for WorkLog hours sign or status-choice membership on ORM/admin paths (SA-13); unbounded leave adjustments (SA-12); writable system-role slug (SA-11).

Views/viewsets: uniform per-action permission gates (require_perm) plus queryset self-scoping — defence in depth verified statically for every viewset. Service-layer mutations (clock actions, approvals) consistently use transactions, select_for_update re-fetch, and the retry_on_db_lock decorator; the custom exception handler yields a uniform {detail, errors} envelope and a clean 503 for exhausted SQLite locks. Remaining defects: int() guards (fixed, SA-02), dashboard balance sourcing (SA-07), set-password gate (SA-09), employee-code race (SA-10), GET-with-side-effects (SA-14), per-row usage queries (SA-15), plain-array list endpoints (SA-16), hard-delete vs soft-cancel (SA-20).

Serializers: validation is thorough (overlap/quota on leave, assignment+24h+completed on worklogs, self-protection and password validators on users, future-date guards). Identical Review* serializer classes are duplicated per app (SA-17). Two serializers reach into self.initial_data for user_id on-behalf logic — safe for write paths (guarded by permission checks), brittle if reused for reads.

URLs/middleware: config/urls.py orders health before the SPA catch-all, guards the catch-all against api/admin/static/media prefixes and path traversal (is_relative_to), and health probes SELECT 1 with a bare-except 503 (appropriate for a liveness probe). Middleware order (Cors → Security → WhiteNoise → Session → Common → CSRF → Auth → Messages → XFrame) follows the corsheaders/whitenoise guidance; no ordering issue found.

Auth/permissions: SimpleJWT rotation+blacklist, username-or-email login, Django password validators (min 8), baseline+direct+group+role permission union with superuser bypass and inactive-user denial. Open hardening items: SA-06 (insecure fallbacks), SA-09, SA-27 (no throttling; password change does not revoke other refresh tokens), SA-28 (client token storage). The intentional signals import in accounts/apps.py (noqa: F401, registers the post_migrate role seeder) was confirmed NOT dead code — the AST scan false-positive is documented so nobody "fixes" it later.

## 5. Configuration analysis (summary)

Dependencies: backend requirements.txt is fully pinned (Django 5.0.9, DRF 3.15.2, simplejwt 5.3.1, cors-headers 4.4.0, django-filter 24.3, psycopg 3.2.13, dj-database-url 2.2.0, gunicorn 22.0.0, whitenoise 6.6.0, python-dotenv) and pip check is clean — but the Django pin is end-of-life (SA-05). Frontend package.json uses caret ranges with a committed lockfile in sync (npm ls clean, audit 0). Recommendation stands: treat the lockfile as the reproducible truth for JS; consider hash-pinning or dependabot-style updates for Python in the upgrade project.

Environment variables: backend code reads 26 names; .env.example documents 19. Undocumented code-side names: DATABASE_URL (Render-injected, documented in DEPLOY_RENDER), RENDER_EXTERNAL_HOSTNAME / RENDER_EXTERNAL_URL (platform-injected), DJANGO_SECURE_SSL_REDIRECT, DJANGO_HSTS_SECONDS, DJANGO_HSTS_INCLUDE_SUBDOMAINS, FRONTEND_DIST_DIR (operator-facing, missing from the example — SA-23). Frontend reads only VITE_API_URL (+ Vite DEV builtin); its .env.example correctly explains same-origin production. No variable is referenced in code but absent from .env.example in a way that breaks local setup (all code vars have safe defaults except secrets — SA-06).

CORS/CSRF/hosts: CORS is explicit-origin only (no wildcard) with credentials allowed; DEBUG adds an any-localhost-port regex (gated to DEBUG, accepted dev convenience — only dangerous combined with SA-06 if DEBUG were ever true in a deployed env). CSRF_TRUSTED_ORIGINS derives from HTTPS CORS origins only; the JWT API is not cookie-authenticated so CSRF exposure is confined to Django admin/session surfaces, which keep stock protections. ALLOWED_HOSTS is env-driven plus the Render hostname, never *. Production branch (DEBUG=false) enables proxy-SSL header, SSL redirect (env-default true), secure session/CSRF cookies, nosniff, HSTS 31536000 with subdomains, and X-Frame DENY — deployment check in that mode clears everything except SA-25.

Database: precedence DATABASE_URL > DB_ENGINE=postgres params > SQLite file is explicit in code; SQLite gets timeout 20 + WAL/busy_timeout via connection_created; Postgres uses conn_max_age 60. Traps noted: a stray DATABASE_URL silently overrides POSTGRES_* settings (documented behaviour, SA-23-adjacent), and docker-compose defaults (local-only, .gitignored env) use weak default credentials for the throwaway local DB — acceptable locally, must never be reused on a real host.

Static/media: STATIC_URL "static/" normalises to /static/ through the storage layer (verified, §8) — no nested-admin asset bug. Production uses WhiteNoise compressed-manifest storage fed by build.sh collectstatic; DEBUG uses the plain staticfiles storage. MEDIA_URL/ROOT are configured but nothing uploads files (no FileField anywhere) — dead config (SA-24). The SPA is served by Django from frontend/dist with hashed-asset immutable caching; path traversal is guarded.

Render: build.sh (pip install → npm ci → vite build → collectstatic, errexit) and start command (migrate --noinput then gunicorn 2 workers/4 threads/timeout 120 on $PORT) are coherent; healthCheckPath /api/health/ matches urls.py; PYTHON_VERSION 3.12.3 duplicates .python-version consistently; DJANGO_DEBUG=false and generated DJANGO_SECRET_KEY are set in render.yaml; DATABASE_URL is injected from the database. Residual deployment risks (free-Postgres 30-day expiry, authoritative hostname) remain Q-14 from Phase 0 — unchanged by this phase.

DEBUG posture: production is DEBUG=false via Render env (verified in yaml, not assumed). The code-level defaults (DEBUG true, known dev secret) are the SA-06 hardening item, not a current production exposure.

## 6. Fixes applied in Phase 1 (confirmed low-risk, no business-behaviour change)

| Issue | Files changed | What changed | Verification after fix |
|---|---|---|---|
| SA-01 | frontend/src/pages/Login.jsx | Demo-account buttons (and their credential data) now render only when import.meta.env.DEV is true; production builds tree-shake them out | Fresh npm run build succeeds; rg scan of frontend/dist finds neither the demo credential string nor the demo UI text (both were present pre-fix) |
| SA-02 | backend/apps/attendance/views.py, backend/apps/worklogs/views.py | update() owner check now parses user_id in try/except (TypeError, ValueError) → 400 "valid user id" instead of an unhandled ValueError → 500. Successful-path behaviour unchanged | Throwaway isolated test (created, run, deleted — not committed): malformed "abc" → 400, wrong-owner id → 400, both Bad Request. Full suite still 76 OK. Permanent coverage: add to Phase 2 (TC-XCUT-06 family) |
| SA-03 | frontend Corrections.jsx, Leave.jsx, Users.jsx, WorkLogs.jsx | Removed unused imports: useMemo (Corrections/Leave/Users), Pagination (Leave), Badge (WorkLogs) | AST/text scan clean for named imports; production build passes |
| SA-04 | 10 backend files (attendance models/tests, worklogs tests, core utils/views/seed_demo, leaves models/serializers/services/views) | Removed 13 unused imports (incl. duplicate-name cleanup in core/views project imports) | AST re-scan: only the intentional signals import remains flagged; manage.py check clean; compileall OK; 76 tests OK; no migration drift |

Deliberately NOT fixed in Phase 1 (business-visible or policy-dependent — routed to the register): SA-05 (dependency upgrade), SA-06 (default-flip could break local quickstart), SA-07/SA-08 (numeric outcomes change), SA-09 (authorisation semantics), SA-10 (needs transactional design), SA-11/SA-12 (validation policy), SA-26 (needs Q-01..Q-03 answers first), SA-27 (security policy), SA-21 (optional dead-export removal — zero benefit/risk tradeoff, left as utility surface).

Git footprint of Phase 1 fixes: 17 modified files, +38/−39 lines. No tests deleted, no dependency changes, no migrations, no commits made (working tree left for owner review).

## 7. Issue register

### SA-01 — Demo credentials shipped in production login UI and JS bundle [High] [FIXED]
- Location: frontend/src/pages/Login.jsx — DEMO_ACCOUNTS constant (top of file) and the demo-accounts button block in the login card; reproduced in frontend/dist/assets/*.js.
- Description: The login page rendered one-click buttons pre-filling documented demo usernames WITH their passwords, in every build including production. Anyone opening the deployed site could read the demo admin credential from page or bundle. Harmless only if seeded demo accounts provably do not exist in production with those passwords — an assumption a static review must not make.
- Reproduction: rg "Admin@" frontend/dist located the built bundle pre-fix; the demo-accounts markup was present in the same bundle.
- Recommendation: Gate behind import.meta.env.DEV (done). Longer term: remove demo buttons from the product entirely and keep demo access instructions in README only; additionally confirm no production account still uses a documented demo password (Phase 2/ops task, do not do in chat).

### SA-02 — Unguarded int(user_id) → 500 on malformed PATCH [Medium] [FIXED]
- Location: backend/apps/attendance/views.py AttendanceViewSet.update; backend/apps/worklogs/views.py WorkLogViewSet.update.
- Description: Both overrides converted request.data["user_id"] with bare int() before serializer validation. A non-numeric or structured value (e.g. "abc", [1], {"x":1}) raises ValueError/TypeError outside DRF error handling → HTTP 500 HTML instead of the uniform 400 envelope.
- Reproduction: code-path trace (no handler in view or api_exception_handler for ValueError); post-fix dynamic verification via throwaway test — malformed id returns 400, wrong owner returns 400 (see §6).
- Recommendation: Done. Phase 2: add permanent regression tests for both endpoints (TC-XCUT-06).

### SA-03 — Unused frontend imports [Low] [FIXED]
- Location: Corrections.jsx (useMemo), Leave.jsx (useMemo, Pagination), Users.jsx (useMemo), WorkLogs.jsx (Badge); each verified by text search to occur only on its import line.
- Description: Dead imports add bundle noise and mask real dependencies; with no linter configured they accumulated silently.
- Reproduction: custom scan (named-import usage count per file) before/after.
- Recommendation: Done. Prevent recurrence via SA-29 (ESLint).

### SA-04 — Unused backend imports [Low] [FIXED]
- Location: attendance/models.py (timezone), attendance/tests.py (Role), worklogs/tests.py (Decimal), core/management/commands/seed_demo.py (settings), core/views.py (timezone, ProjectAssignment), core/utils.py (date, time), leaves/models.py (timedelta), leaves/serializers.py (date, timezone), leaves/services.py (date, timedelta, next_month), leaves/views.py (timezone).
- Description: 13 unused imports across 10 files; AST scan confirmed each has no Name reference. accounts/apps.py signals import looks unused but is intentional (noqa: F401 registers the post_migrate seeder) and was retained.
- Reproduction: AST scan pre-fix listed all 13; post-fix scan lists only the intentional signals import.
- Recommendation: Done. Prevent via SA-29 (ruff).

### SA-05 — Django 5.0.x is end-of-life; backend pins are from the 5.0 era [High] [OPEN]
- Location: backend/requirements.txt (Django==5.0.9; DRF 3.15.2, simplejwt 5.3.1, gunicorn 22.0.0, whitenoise 6.6.0 alongside).
- Description: The Django 5.0 series stopped receiving security patches in April 2025 (superseded by 5.1/5.2 LTS). Running an unpatched framework in production accumulates known-vulnerability risk even though today's pip check/audit of the installed tree is clean. This is the one HIGH residual item.
- Reproduction: requirements.txt pin vs Django release lifecycle; no code execution needed.
- Recommendation: Schedule a dedicated upgrade change: Django 5.2 LTS (latest patch) + compatible DRF/simplejwt bumps, full 76-test regression + build + MANUAL smoke of auth/clock/leave flows, then deploy as one reviewed change. Do not hot-swap pins without the test pass. Owner decision needed on timing (Phase 2 can run safely on a copy regardless).

### SA-06 — Insecure code-level fallbacks: known SECRET_KEY and DEBUG=true defaults [Medium] [OPEN]
- Location: backend/config/settings.py (SECRET_KEY env fallback string; DEBUG = env_bool("DJANGO_DEBUG", True)).
- Description: If DJANGO_SECRET_KEY is unset in any environment, a publicly known dev secret is used (session/token forgery risk); if DJANGO_DEBUG is unset, the app runs in debug mode (verbose errors, dev static handling, any-localhost CORS). Render sets both correctly today (generateValue secret, DEBUG=false in render.yaml), so this is hardening against misconfiguration, not a live exposure.
- Reproduction: read settings defaults; deployment check in local env shows W009/W018.
- Recommendation: When DEBUG=false require a real secret (raise ImproperlyConfigured if missing/short); consider defaulting DEBUG to False and relying on .env.example (which sets it explicitly) for local dev. Behaviour-adjacent (local quickstart) — do as its own reviewed change with README note.

### SA-07 — Dashboard leave balance ignores approved usage (Phase 0 F-01) [Medium] [OPEN]
- Location: backend/apps/core/views.py DashboardSummaryView.get (my_leave_balance block) vs backend/apps/leaves/models.py full/half_available properties (subtract class-level full_days_used/half_days_used defaults of 0) and leaves/serializers.py attach_usage().
- Description: The dashboard reads balance.full_available without attaching derived usage, so after an approved leave the dashboard still shows the full entitlement while /leave-balances/current/ (serializer attaches usage) shows the truth. Two screens disagree; employees are misled about remaining leave.
- Reproduction: static trace (properties depend on instance attributes only set by attach_usage); dynamic confirmation scheduled as TC-DASH-03.
- Recommendation: Call services.attach_usage(balance) in the dashboard before building my_leave_balance (one line, but changes displayed numbers — deliberately deferred to a fix phase with a failing-then-passing test).

### SA-08 — Manual break edits can never reduce total_break_minutes (Phase 0 F-06) [Medium] [OPEN]
- Location: backend/apps/attendance/models.py Attendance.calculate (break_minutes = max(stored_total, pair_minutes)).
- Description: The max() preserves legacy accumulated totals (intentional), but as a side effect an admin shortening or removing a manually entered break pair cannot lower the stored total — subsequent saves keep the inflated break and understated work minutes forever.
- Reproduction: static trace of calculate() across a manual PATCH shortening break_out; dynamic probe scheduled as TC-ATT-12.
- Recommendation: Decide policy (recompute from pair when pair is edited manually; keep max only for legacy rows lacking a pair) and implement with a regression test. Business-visible — deferred.

### SA-09 — Admin set-password requires only change_user (Phase 0 F-12) [Medium] [OPEN]
- Location: backend/apps/accounts/views.py UserViewSet.get_permissions (update/partial_update/set_password → accounts.change_user) and the set_password action acting on any user id in the queryset.
- Description: A custom role granted change_user alone (e.g. to edit profiles) can also reset ANY account's password, including a superuser's — a privilege-escalation path that edit-profile rights should not imply.
- Reproduction: permission trace; dynamic probe scheduled as TC-USR-11 — treat as suspected until executed.
- Recommendation: Require a stronger gate for set-password (e.g. manage_roles or a dedicated perm), and never allow password reset of superusers by non-superusers. Security-semantics change — owner approval needed.

### SA-10 — Employee-code generation is duplicated, divergent, and race-prone [Medium] [OPEN]
- Location: backend/apps/accounts/models.py UserManager._next_employee_code (max-code scan) and backend/apps/accounts/serializers.py UserSerializer._next_employee_code (count+1 with existence loop) — two different algorithms.
- Description: Concurrent user creation (or createsuperuser racing API creates) can compute the same next code; the DB unique constraint then raises IntegrityError — unhandled in the serializer/manager path → 500 instead of a clean response. Duplicated logic also invites future divergence (without the race, the two already differ in edge behaviour after deletions).
- Reproduction: code comparison; concurrency probe TC-USR-14 (Phase 2, isolated DB).
- Recommendation: Single helper with transaction + retry on IntegrityError (try insert, on conflict recompute with jitter/backoff, mirroring retry_on_db_lock), used by both paths.

### SA-11 — System-role slug is writable via the roles API [Medium] [OPEN]
- Location: backend/apps/accounts/serializers.py RoleSerializer (slug is a writable field) + apps/accounts/views.py RoleViewSet (only deletion of system roles is blocked).
- Description: Renaming a system role's slug via PATCH breaks slug-based lookups: ensure_roles()/sync_roles get_or_create by slug would seed a fresh duplicate system role on next migrate, splitting permissions unpredictably.
- Reproduction: serializer field trace; ensure_roles in roles.py keys on slug.
- Recommendation: Make slug read-only when is_system (or immutable in validate()), keeping name/description/permissions editable. Small, but API-contract visible — schedule with tests.

### SA-12 — Leave-balance adjustments are unbounded [Medium] [OPEN]
- Location: backend/apps/leaves/models.py adjustment_full_days/adjustment_half_days (plain IntegerField) and LeaveBalanceSerializer (no range validation); PATCH gated by manage_leave_balance.
- Description: An authorised adjuster can set adjustments to extreme values (±999999), producing absurd entitlements/availability displays and defeating quota intent. No positivity/negativity policy is encoded (negative adjustments are a feature; unbounded ones are not).
- Reproduction: model/serializer field trace; dynamic probe via TC-LVBAL-06 family.
- Recommendation: Add sane bounds (e.g. ±366) at serializer (and optionally DB check), surface 400s in the envelope.

### SA-13 — No DB-level checks for worklog hours sign or status membership [Low] [OPEN]
- Location: backend/apps/worklogs/models.py (hours DecimalField, only unique constraint) and status fields on Attendance/LeaveRequest/Project (choices enforced by forms/serializers only).
- Description: The API validates correctly, but ORM/admin/shell writes can store negative worklog hours or arbitrary status strings, corrupting aggregates that trust the data. Defence-in-depth gap, not an API hole.
- Reproduction: model Meta inspection (no CheckConstraints beyond time ordering/leave dates).
- Recommendation: Add CheckConstraints (hours > 0 AND <= 24; status IN choices per model) in a migration with the SA-05 upgrade or its own change; backfill audit first.

### SA-14 — GET endpoint with write side-effects (leave balances sweep) [Low] [OPEN]
- Location: backend/apps/leaves/views.py LeaveBalanceViewSet.list (ensures a balance row for every active user when year+month given and caller has view_all_leave).
- Description: A read can create up to N balance rows. Idempotent and arguably convenient for the admin balances screen, but it violates GET safety, complicates caching/auditing, and silently writes on behalf of any view_all caller.
- Reproduction: view code trace.
- Recommendation: Keep auto-creation on the current/approve paths (already via ensure_balance); make the list sweep an explicit POST action or compute virtual balances in the serializer. Low urgency at 35 users.

### SA-15 — Per-row usage queries when serializing leave balances (N+1) [Low] [OPEN]
- Location: backend/apps/leaves/serializers.py LeaveBalanceSerializer.to_representation → services.attach_usage → month_usage per balance instance.
- Description: Listing a month for all users issues one usage query per user (plus entitlement reads). Fine at current scale (35 staff), will show in query counts at larger scale; the project already has query-count tests elsewhere, signalling intent to bound this.
- Reproduction: serializer trace; measurable via CaptureQueries in Phase 2.
- Recommendation: Annotate usage in the viewset queryset (conditional Sum over approved requests) and drop per-row attach in representation, or document the accepted bound with a query-count test.

### SA-16 — Inconsistent list response envelopes [Low] [OPEN]
- Location: projects assignments/available-users actions (bare arrays) vs standard paginated {count, results}; permissions/ returns {results:[groups]}; dashboard/summary, records/today, health return bare objects; deletes return 204 (leave cancel is a soft-cancel returning 204).
- Description: Clients already cope (useList branches on Array.isArray), but the inconsistency surprises API consumers and complicates contract testing.
- Reproduction: views/urls inventory from Phase 0 §2.6.
- Recommendation: Document the per-endpoint shapes as the contract (docs/API.md) now; standardise only under an explicit API change. No code fix in Phase 1.

### SA-17 — Duplicated logic across backend and frontend [Low] [OPEN]
- Locations: identical ReviewCorrectionSerializer (attendance/serializers.py) and ReviewLeaveSerializer (leaves/serializers.py); empty MeSerializer subclass (accounts/serializers.py, inherits everything, adds nothing); frontend permission lists duplicated between App.jsx route gates and Layout.jsx nav items; status/tone label maps duplicated between backend choices and frontend ui.jsx/format.js.
- Description: Each duplicate is a drift risk (fix one copy, miss the other). The frontend duplication is already load-bearing: App and Layout must agree or a nav item links to a redirecting route (or vice versa).
- Reproduction: rg comparisons in §2/§4 traces.
- Recommendation: Extract shared review serializer to core; derive Layout nav from the same route-permission table as App (single FRONTEND_ROUTES config); keep backend choices as the source for frontend labels via the API payloads where practical.

### SA-18 — Dead or hard-coded business configuration [Low] [OPEN]
- Location: backend/config/settings.py ATTENDANCE (LATE_AFTER, MAX_WORKLOG_HOURS) vs backend/apps/worklogs/serializers.py (Decimal("24") hard-coded in two validators); inline magic numbers: 90-day leave cap and 10-char reason minimums in leaves/serializers.py, reason minimum in attendance/serializers.py.
- Description: LATE_AFTER is informational and used by no code path; MAX_WORKLOG_HOURS is defined but ignored (changing the env var silently does nothing — Phase 0 F-10). Inline limits are fine functionally but invisible to operators.
- Reproduction: rg shows settings-only references for both keys.
- Recommendation: Either wire MAX_WORKLOG_HOURS into the worklog validators (preferred, one-line each with tests) and either use LATE_AFTER (late flag) or remove it from settings/docs; promote repeated limits to named settings constants.

### SA-19 — Auth boot clears tokens on any /auth/me/ failure [Low] [OPEN]
- Location: frontend/src/context/AuthContext.jsx loadMe (catch → clearTokens + setUser(null)).
- Description: A transient network error or API 500 during app load destroys a valid session and bounces the user to /login, even though the refresh token may still be valid (the axios interceptor would have recovered a 401; non-401 failures land here).
- Reproduction: catch-block trace in AuthContext vs client.js interceptor behaviour.
- Recommendation: Only clear tokens on 401; on other errors keep tokens and surface a retryable error state (FullScreenLoader already exists for the loading branch).

### SA-20 — Correction cancellation hard-deletes; leave cancellation soft-cancels [Low] [OPEN]
- Location: backend/apps/attendance/views.py AttendanceCorrectionViewSet.destroy (instance.delete()) vs backend/apps/leaves/views.py LeaveRequestViewSet.destroy (status=cancelled).
- Description: Cancelling a pending correction erases the request (and its reason) from history, while cancelling a pending leave preserves an auditable cancelled row. Inconsistent audit semantics for two sibling workflows; dashboard/history counts also differ in kind.
- Reproduction: view traces.
- Recommendation: Align on soft-cancel (add cancelled status to AttendanceCorrection with migration) or document why corrections are disposable. Needs a migration — schedule deliberately.

### SA-21 — Exported-but-unreferenced frontend utilities [Low] [OPEN]
- Location: frontend/src/utils/format.js — fmtDateShort, dateFromIso, addDays, humanize have no importers and no internal callers; frontend/src/api/client.js getAccessToken is used internally but exported unnecessarily.
- Description: Dead exports inflate the apparent API surface of utils and survive tree-shaking audits. localDateString is also exported-but-unimported externally yet used internally (todayInput) — keep the function, drop only the export if desired.
- Reproduction: cross-file reference scan (custom script + rg spot checks).
- Recommendation: Delete the four truly dead functions or keep them as an intentional utility library with a comment; decide in one tidy-up commit. Not done in Phase 1 (zero user benefit, small churn).

### SA-22 — Modal accessibility/focus gaps [Low] [OPEN]
- Location: frontend/src/components/ui.jsx Modal (useEffect on [open, onClose]; backdrop mousedown-to-close; no focus trap, initial focus, or focus return).
- Description: Keyboard users can tab behind modals and focus is lost on close; inline onClose props from pages change identity per render, re-subscribing the Escape listener frequently (harmless but noisy). aria-modal/role are present (good), Escape works, body scroll locks.
- Reproduction: component trace §§3.
- Recommendation: Phase 2 UI pass: focus first focusable on open, trap Tab, restore focus to trigger; stabilise onClose with useCallback at call sites or ref-forwarding inside Modal.

### SA-23 — Undocumented operator env vars [Low] [OPEN]
- Location: backend/.env.example vs backend/config/settings.py.
- Description: DJANGO_SECURE_SSL_REDIRECT, DJANGO_HSTS_SECONDS, DJANGO_HSTS_INCLUDE_SUBDOMAINS and FRONTEND_DIST_DIR are read by settings but absent from .env.example; DATABASE_URL and RENDER_EXTERNAL_* are platform-injected and documented only in DEPLOY_RENDER.md. First-time self-hosters cannot discover the security toggles.
- Reproduction: env inventory script (§2).
- Recommendation: Add the four operator vars (commented, with safe defaults noted) to backend/.env.example; mention DATABASE_URL precedence in the same file header.


### SA-24 — Media settings configured but unused [Low] [OPEN]
- Location: backend/config/settings.py MEDIA_URL/MEDIA_ROOT; no FileField/ImageField/upload_to anywhere in backend/apps.
- Description: Dead configuration invites misunderstanding (reviewers hunt for an upload surface that does not exist). Harmless at runtime.
- Reproduction: rg for file fields — zero hits.
- Recommendation: Remove MEDIA_* settings or document as reserved. Trivial cleanup, bundle with SA-23 doc pass.

### SA-25 — HSTS preload not enabled (deployment-check advisory) [Low] [OPEN]
- Location: backend/config/settings.py production branch (SECURE_HSTS_SECONDS set, preload unset); surfaced as security.W021 in the DEBUG=false deploy check.
- Description: Without SECURE_HSTS_PRELOAD the domain cannot join the browser preload list. This is a hardening nicety, not a vulnerability; note the deploy check's other warning (W009) was an artefact of the dummy secret used for the probe.
- Reproduction: manage.py check --deploy with DEBUG=false (§2).
- Recommendation: Set preload only if/when the domain is actually submitted to the preload list and HTTPS-only is guaranteed for all subdomains; otherwise leave unset deliberately.

### SA-26 — README drift vs code (Phase 0 F-03) [Low] [OPEN]
- Location: README.md (full-day 480 in two tables vs code 420; "64 tests" vs actual 76; "multiple breaks accumulate" vs one-break-pair code; MAX_WORKLOG_HOURS row implying configurability).
- Description: Onboarding docs currently misstate three behaviours that Phase 2 testing must pin down. Fixing prose before the policy questions (Q-01..Q-03) are answered would just re-encode guesses.
- Reproduction: README vs settings/services traces (Phase 0 §3, F-03).
- Recommendation: After owner answers Q-01..Q-03, correct README + .env.example in one doc commit; values must be re-verified against settings/services, not copied from either source blindly.

### SA-27 — No login throttling; password changes do not revoke existing refresh tokens (Phase 0 F-08/F-11) [Medium] [OPEN]
- Location: backend/config/settings.py REST_FRAMEWORK (no throttle classes) and accounts serializers/views password-change paths (set_password + save, no token blacklist sweep).
- Description: Unlimited credential guessing against /auth/login/ (mitigated only by password strength), and a stolen refresh token survives the victim changing their password (up to the 7-day refresh lifetime) because change paths never touch the token blacklist. Inactive-user login also collapses to the generic invalid message (the is_active branch is unreachable through authenticate()).
- Reproduction: settings/serializer traces; dynamic probes TC-AUTH-05/16/17/18 in Phase 2.
- Recommendation: Add DRF scoped throttling for login (and refresh), blacklist all outstanding refresh tokens on password change/reset (simplejwt OutstandingToken per user), and keep the generic inactive message (anti-enumeration) while documenting it. Security-policy change — owner approval + tests.

### SA-28 — JWTs stored in localStorage [Low] [OPEN]
- Location: frontend/src/api/client.js (access/refresh in localStorage), consumed by interceptors and AuthContext.
- Description: Any future XSS would expose both tokens. Current XSS surface is small (no dangerouslySetInnerHTML found, React escapes by default, no third-party scripts), so this is residual/accepted-risk territory rather than a live hole — but it caps the value of SA-27 fixes while tokens remain script-readable.
- Reproduction: client.js token helpers trace.
- Recommendation: Long-term move to httpOnly secure refresh cookie with CSRF protection (architectural change — separate proposal). Near-term: keep the no-XSS-surface discipline (no dangerouslySetInnerHTML, dependency audits per release).

### SA-29 — No lint or type-check gates configured [Low] [OPEN]
- Location: frontend/package.json (no lint/typecheck scripts, no eslint/typescript deps, no configs), backend/requirements.txt (no ruff/flake8/mypy), no CI workflow files in repo.
- Description: SA-03/SA-04 (dead imports) accumulated precisely because nothing checks them; Phase 1 had to substitute ad-hoc scans. Runtime correctness is unaffected today (build + 76 tests pass), but every future change flies without the cheapest safety net.
- Reproduction: tooling inventory (§2) — binaries absent in both trees.
- Recommendation: Add dev-only tooling in a separate change: ESLint flat config + react-hooks rules and Ruff (backend) wired as npm/CI checks; TypeScript incremental adoption optional (checkJs at low strictness first). None of this should land inside a feature diff.

### SA-30 — Logout returns 200 for invalid refresh tokens [Info] [OPEN]
- Location: backend/apps/accounts/views.py LogoutView.post (TokenError swallowed → 200; missing token → 400).
- Description: Deliberate idempotent-logout behaviour: logging out with an already-blacklisted/expired token succeeds silently. Defensible UX, but it makes token-state probing indistinguishable and is undocumented in docs/API.md.
- Reproduction: view trace; Phase 2 TC-AUTH-12 will pin the behaviour.
- Recommendation: Keep, but document explicitly in docs/API.md (accepted behaviour) so future reviewers do not "fix" it into a breaking change.

Carried Phase 0 findings status after Phase 1: F-01→SA-07, F-03→SA-26, F-04 (baseline vs README matrix) unchanged pending Q-03 (no new SA number; policy), F-05 (one-break policy) pending Q-02, F-06→SA-08, F-07 (leave-approval side-effects) unchanged — reaffirmed statically, needs Phase 2 dynamics (TC-LEAVE-08/16), F-08/F-11→SA-27, F-09 (reporting semantics) unchanged pending Q-11, F-10→SA-18, F-12→SA-09, F-13 (system-role permission editability) reaffirmed — recommend folding into SA-11's fix (protect system-role structure in serializer).

## 8. Checked and found OK (no issue raised)

- STATIC_URL normalisation: storage layer returns /static/... (absolute) despite the relative setting — verified by execution.
- Middleware order and WhiteNoise placement; CorsMiddleware first per corsheaders guidance.
- SPA serving: traversal guard (is_relative_to), api/admin/static/media exclusions, hashed-asset immutable caching, extension-carrying 404s.
- Health probe: DB SELECT 1 → ok/503 JSON.
- SQLite resilience: WAL + busy_timeout on connect, retry decorator on write services, select_for_update re-fetch in approvals, clean 503 envelope on lock exhaustion.
- Password policy: Django validators (similarity/common/numeric/min-8) on create, self change, and admin reset; current-password verification on self change.
- Permission model mechanics: baseline+direct+group+role union, superuser bypass limited to superusers, inactive users receive nothing, per-instance cache invalidated on save; seeded system roles + sync_roles; viewset gates + queryset scoping on every endpoint.
- No wildcard CORS/ALLOWED_HOSTS; production security branch (secure cookies, SSL redirect, HSTS, nosniff, X-Frame DENY, proxy header) correctly gated on DEBUG=false and verified via deploy check.
- No source-level secrets: env-driven secrets, .env/db/venv/node_modules/dist git-ignored and untracked; the only hard-coded credentials were the SA-01 demo set (now dev-only). Seed/demo passwords remain in seed_demo/README for LOCAL use and must be rotated anywhere real (operational note, not a finding against the demo seed itself).
- Frontend hygiene: no console.* / debugger / TODO / FIXME / dangerouslySetInnerHTML in src; list keys present; effect cleanups correct in Modal, Layout, Attendance timer, hooks; Dashboard null-guards present; forms uniformly map server field errors.
- Build/dependency integrity: vite build, Django checks, test suite, npm audit (0), pip check — all green (§2).

## 9. Readiness decision for Phase 2

Decision: CONDITIONAL GO — Phase 2 (dynamic testing per TEST_CASES.md) may proceed on an isolated copy/test database. The static gate itself is green: system check clean, no migration drift, 76/76 tests pass, production build passes, audits clean, and every Phase-1-fixable confirmed issue is fixed with verification evidence (§6).

Conditions and notes for Phase 2 entry:
1. Product-owner answers still required for clean expectations: Q-01 (420 vs 480), Q-02 (one vs multiple breaks), Q-03 (baseline vs README role matrix) — Phase 2 can execute against code behaviour meanwhile, but pass/fail judgement on TC-CALC/TC-BRK/TC-ROLE boundary cases needs the answers. Q-14 (authoritative prod URL/DB plan) gates only TC-PROD.
2. SA-05 (Django EOL upgrade) is HIGH but is an upgrade project, not a Phase 2 blocker: run dynamic tests on a DB copy first; schedule the 5.2 LTS upgrade as its own change with regression afterwards (re-run this static gate post-upgrade).
3. Phase 2 must convert the suspected items into dynamic evidence before any fix: SA-07 (TC-DASH-03), SA-08 (TC-ATT-12), SA-09 (TC-USR-11), SA-10 (TC-USR-14), plus permanent regression tests for SA-02 and SA-01 (bundle scan in CI).
4. Environment discipline from Phase 0 stands: isolated DB copy for anything mutating, never seed_demo --reset against a valued database, Asia/Kathmandu pinned, no production writes without written approval.
5. Recommended Phase 2 order: TC-AUTH → TC-ROLE → TC-CALC → TC-ATT/TC-BRK → TC-CORR → TC-LEAVE/TC-LVBAL → TC-PROJ/TC-ASGN/TC-LOG → TC-USR → TC-DASH/TC-XCUT → TC-UI → TC-CONC → TC-PROD (TEST_PLAN §7).

No deployment was performed in Phase 1. The SA-01 fix changes the next production build (demo buttons disappear outside dev) — include it in whatever release next deploys, and confirm no production account relies on a documented demo password before that deploy.
