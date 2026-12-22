# Attendly — PRODUCTION SMOKE TEST REPORT  (Phase 9: Render deployment verification)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System on Render |
| Phase executed | Phase 9 — Render Deployment and Production Smoke Testing (read-only) |
| Date | 2026-12-22 (probe timestamps ~07:31–07:33 GMT per response Date headers) |
| Targets probed | https://attendance-management-system-4t12.onrender.com (legacy hostname) and https://matriflow.onrender.com (desired hostname) |
| Method | Plain HTTPS GET/OPTIONS/empty-POST probes (stdlib client, no auth), header/asset inspection, curl-equivalent checks, and one browser load of the prod login page (snapshot + console + network). No credentials were used against production, no records were created/changed, no service was restarted/redeployed/migrated. |
| Companion | API_INVENTORY.md · SECURITY_REPORT.md · PERFORMANCE_REPORT.md · render.yaml/build.sh (static config review) |

## 1. Deployment health — verdict: LIVE on the legacy hostname; desired hostname dead; deployed code is stale

| Check | matriflow.onrender.com | attendance-management-system-4t12.onrender.com |
|---|---|---|
| GET /api/health/ | 404 text/plain (edge) | 200 {"status":"ok","database":"ok"} — first hit 33,710ms (cold start), second 333ms |
| GET / and /login | 404 | 200 text/html SPA (cache-control: no-cache), browser renders login correctly |
| API unauthenticated | 404 | 401 JSON envelope on /api/users/ and /api/auth/me/ (correct) |
| /admin/ | 404 | 302 → /admin/login/?next=/admin/ (correct) |
| JS/CSS assets | 404 | 200, gzip-encoded at the edge (JS transfer 111,512 B / decoded 372,480 B; CSS 8,321/42,062 B), Cache-Control: public, max-age=31536000, immutable |
| Django admin static (/static/admin/css/base.css) | 404 | 200 text/css gzip (WhiteNoise/collectstatic working) |
| Database connectivity (via health SELECT 1) | n/a (no origin) | OK (database: ok) |

Version fingerprint: the deployed JS asset is index-D-xO1K9u.js (372,480 B decoded) — byte-size identical to the pre-fix monolithic build from Phase 1, not the current local dist (lazy routes, index-CLcZHUpP.js main 274,325 B). GitHub origin main is 73f1e9e, identical to the local HEAD commit; every Phase 1–8 fix exists only as uncommitted changes in the local working tree. Conclusion: production runs commit 73f1e9e code (see PROD-05).

Cold start: the first health request after idle took 33.7s (free-tier sleep/spin-up), warm requests ~0.3s from this network. This is the dominant user-facing latency issue on the free plan (first login of the day pays it).

## 2. Configuration verification (live-verified vs static vs blocked)

| Area | Evidence | Verdict |
|---|---|---|
| HTTPS | http:// legacy health → 301 to https:// same path; HSTS header present on HTTPS responses (max-age=31536000; includeSubDomains) | PASS (SEC-11 preload opt-in still absent) |
| Security headers | X-Frame-Options: DENY, X-Content-Type-Options: nosniff, Referrer-Policy: same-origin, Cross-Origin-Opener-Policy: same-origin on app responses; no Content-Security-Policy header | PASS except CSP (PROD-07/SEC-07) |
| CORS | Preflight from evil origin → 200 with NO Access-Control-Allow-Origin; preflight from the prod origin itself → ACAO echo + credentials. Same-origin deployment works; foreign origins correctly unallowed | PASS |
| CSRF | Django admin enforces CSRF (Phase 7 live check locally: tokenless admin POST → 403); API is JWT-bearer only (session ignored — Phase 3/4); prod admin correctly redirects anonymous to login | PASS (indirect/static + prior live) |
| Allowed hosts | Prod hostname serves 200s (no DisallowedHost); matriflow hostname 404s at the edge before reaching Django (host not bound to the service, PROD-02) | PASS for legacy host |
| Static files | Immutable-cached hashed assets 200 gzip; admin CSS 200; index no-cache | PASS |
| Favicon | /favicon.svg and /favicon.ico both 404 HTML; prod index has no icon link | FAIL (PROD-04, cosmetic) |
| Backend env vars (values) | Not accessed (no Render token): inferred healthy — DEBUG=false behaviour (prod headers, JSON errors, no technical pages), DB connected (health ok), JWT 401s consistent. SECRET_KEY/DATABASE_URL values never inspected | INFERRED-OK, direct verification BLOCKED |
| Frontend env | Prod build uses same-origin /api (asset/API paths verified working from the prod origin); VITE_API_URL not visible/needed | PASS (behavioural) |
| Migrations in prod DB | Cannot inspect without DB/admin access (BLOCKED). Indirect: app boots, health SELECT 1 OK, auth endpoints respond normally — schema is at least compatible with the deployed code | INDIRECT-OK, direct BLOCKED |
| Render deployment status / build & runtime logs | BLOCKED — no RENDER_API_TOKEN in this environment (presence-checked only) and no dashboard access. No 500s were observed in any probe response, but that is not a substitute for log review | BLOCKED |

Local-vs-prod differences that matter: prod is DEBUG=false + Postgres + Gunicorn (Linux) + WhiteNoise + edge gzip; local staging used SQLite + threaded runserver. Behavioural divergences found are version lag (PROD-05), not configuration errors: every prod/code difference observed (HTML 404s, favicon, demo buttons, single bundle) is explained by prod running 73f1e9e while local fixes are uncommitted.

## 3. Production smoke results (read-only executed; mutating flows BLOCKED)

Executed (no credentials, no data created):
- Health, frontend availability, login-page render (browser snapshot + console/network): PASS — page renders correctly; only favicon 404s in console/network.
- API communication from the browser's perspective: same-origin /api works (401 JSON envelopes, empty-login POST → 400 field errors with envelope, no traceback).
- Unauthenticated access control: /api/users/ and /api/auth/me/ → 401 JSON. PASS.
- CORS preflight (allowed own origin / disallowed foreign origin): PASS as above.
- Admin boundary: /admin/ → 302 login. PASS.

BLOCKED (no dedicated production test accounts were provided; per instructions no employee/demo credentials were used against production and no fake records were submitted):
- Valid login + logout with a real account, dashboard data loading for a signed-in user.
- Check-in/check-out, break management, work-log submission, project access for an assigned user, leave request/approval viewing, supervisor team views — all require authenticated sessions and would create/modify prod records.
Recommendation: create dedicated e2e_* test accounts in production (or better, a Render staging service cloned from prod config with its own DB), then re-run Phase 6 scenarios against staging and only the read-only subset above against prod.

## 4. Production-specific bugs

### PROD-01 — Demo login buttons with embedded credentials visible on the production login page [High if demo accounts exist in prod DB; Medium exposure otherwise]
- Evidence: browser snapshot of https://attendance-management-system-4t12.onrender.com/login shows four one-click demo buttons (Administrator/Supervisor/Project Manager/Employee) filling documented demo credentials; deployed JS hash (index-D-xO1K9u.js) is the exact pre-fix build proved in Phase 1 to embed those credential strings.
- Impact: if seed_demo was ever run against the production database, anyone on the internet can one-click log in — including as Administrator. Whether those accounts exist in prod DB was NOT tested (no login attempts were made against production).
- Action (owner, urgent): check the prod database for the demo usernames (admin/supervisor/manager/emp01…) and disable/delete or rotate them immediately if present; deploy the already-built local fix (demo buttons dev-gated, Phase 1 SA-01) with the next release. Treat as High until the DB check clears it.

### PROD-02 — Desired hostname matriflow.onrender.com has no service bound (404) [Medium]
- Evidence: every path on matriflow.onrender.com returns an edge 404 text/plain "Not Found" (~0.3s, Cloudflare/Render edge, never reaches Django), while the legacy hostname serves the app. Consistent with the Phase 0 note that obtaining matriflow.onrender.com requires recreating the service under that name (rename/blueprint name alone does not bind it).
- Impact: any user/bookmark/documentation pointing at matriflow.onrender.com gets a dead page. Fix: recreate/rename properly in Render (or add custom domain) and update all references; verify with this same probe set afterwards.

### PROD-03 — Production runs stale code; all Phase 1–8 fixes are undeployed [Medium]
- Evidence: git ls-remote origin main == local HEAD 73f1e9e; deployed asset hash/size match the pre-fix build; prod behaviours match 73f1e9e (HTML 404s below, favicon, demo buttons, monolithic bundle). Local working tree carries the fixes uncommitted (302-test suite, security hardening, lazy bundle).
- Impact: known-fixed defects remain live: BUG-08 HTML 404s (PROD-04a below), FE-01 favicon noise, FE-02 ErrorDetail repr in UI errors (affects prod login error text — same handler code), SEC-01 defaults, SEC-02 filter bug, SEC-03 refresh minting, dashboard balance (BUG-01), set-password gate (BUG-03), token revocation (BUG-06), balances N+1, un-split bundle.
- Action: review the diff, commit in batches, deploy through the normal Render pipeline, then re-run this read-only probe set (expect: JSON 404 envelope, favicon 200, no demo buttons, lazy chunks).

### PROD-04 — Unknown /api/ paths return Django HTML 404 in production [Low]
- Evidence: GET /api/does-not-exist/ → 404 text/html plain page (Phase 3 BUG-08 fix exists locally, undeployed). No data exposure (DEBUG=false generic page); frontend error parsing would show raw HTML if ever hit.

### PROD-05 — Favicon 404 on every page [Low]
- Evidence: /favicon.svg and /favicon.ico → 404; index has no icon link; browser console shows repeated favicon 404s. Cosmetic + console noise only (FE-01 fix exists locally, undeployed).

### PROD-06 — Free-tier cold start ~34s on first hit after idle [Info/Low]
- Evidence: first health probe 33,710ms, immediate repeats ~300ms. Users hitting a slept service wait ~30s+ (login page load included). Mitigation is plan-level (always-on/paid instance) — a cost decision for the owner; no code fix applies.

### PROD-07 — No Content-Security-Policy header in production [Low]
- Evidence: CSP absent on all probed prod responses (carried SEC-07). Clickjacking still covered by X-Frame-Options: DENY; add a tested conservative CSP with the next deploy (see SECURITY_REPORT SEC-07 for the suggested policy shape and dev-mode caveat).

## 5. Log verification — BLOCKED

Render build/runtime logs could not be inspected: no RENDER_API_TOKEN is available in this environment (presence-checked, value never accessed) and no dashboard session was provided. Indirect signals from probes: no HTTP 500s observed across 24 prod requests (all expected statuses), health endpoint reports database ok, and the browser console shows only favicon 404s. These do NOT substitute for log review — specifically unanswered from logs: historical 500 rate, DB error frequency, restarts/deploy history, and whether the current deploy even succeeded cleanly on its last auto-deploy. Enable token-based log access (scoped Render API key) or export logs for the follow-up verification.

## 6. Blocked tests and reasons (consolidated)

| Blocked item | Reason | Unblock path |
|---|---|---|
| Authenticated prod smoke (login/logout/dashboard data, clock, breaks, worklogs, projects, leave, supervisor flows) | No dedicated production test accounts provided; using demo/employee credentials against prod was prohibited by safety rules and task instructions | Owner creates dedicated e2e_* prod accounts (or staging clone) with isolated test data + cleanup agreement; re-run Phase 6 scenarios there |
| Valid-credential login verification (incl. whether demo accounts exist in prod DB) | Same as above — deliberately not attempted | Owner-side DB check for PROD-01 (read-only admin query) |
| Render deployment status, build logs, runtime logs, restart history | No Render API token/dashboard access in this environment | Provide scoped RENDER_API_TOKEN or log exports |
| Prod DB migration state, env var values, DB plan/expiry confirmation | No DB/dashboard access | Owner confirms in Render dashboard (DB plan + expiry date especially — free Postgres expires 30 days after creation per render.yaml) |
| Load/cold-start beyond single probes | Load testing prod without explicit authorization is prohibited | Staging load run (Phase 8 harness) against a cloned service |

## 7. Recommended sequence

1. Owner: check prod DB for demo accounts (PROD-01) and rotate/remove immediately if present.
2. Review + commit the local working tree (Phases 1–8), deploy via Render (auto-deploy on push to main), then re-run this read-only probe set — expect JSON 404s, favicon 200, no demo buttons, lazy chunks, and re-check the login error message renders cleanly (FE-02).
3. Fix the matriflow hostname binding (PROD-02) and update any published links.
4. Provide a scoped Render API token for log/deployment verification; confirm Postgres plan/expiry and service plan (cold-start PROD-06) in the dashboard.
5. Stand up a staging service for pre-prod smoke (Phase 6 scenarios) so future releases never need credentialled probes against production.
