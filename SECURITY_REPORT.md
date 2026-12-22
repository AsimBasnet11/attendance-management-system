# Attendly — SECURITY TEST REPORT  (Phase 7)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System (Django 5.0.9 + DRF/JWT backend, React 18 SPA frontend, Render single-service deployment) |
| Phase executed | Phase 7 — Application Security Testing (authorized assessment, staging-equivalent isolation) |
| Date | 2026-12-21 |
| Method | Automated security probes as Django tests (apps/core/tests_phase7.py, 22 tests) on the isolated test DB with dedicated p7_* accounts; live wire checks (curl) against a throwaway DEBUG=false server; browser stored-XSS rendering checks on a seeded temp DB; static source/config scans. No destructive exploitation, no credential attacks against real accounts, no DoS/load testing. Temp servers/DBs/token-bearing files were deleted after the run. |
| Retest status | Full backend suite after fixes: 302 tests OK (280 prior + 22 new). Frontend production build verified in Phase 5. |
| Caveat | Absence of a finding in a tested area is evidence for that area only, not a guarantee of security. No commercial scanner (ZAP/Burp) was available in this environment; coverage is manual + framework-level probes as itemised per OWASP category in §3. |

## 1. Executive summary

Overall posture is strong for an internal HR/finance-adjacent app: parameterized ORM everywhere (no raw SQL beyond constant health/PRAGMA statements), React text-rendering that neutralises stored/reflected XSS (browser-verified), DB-resolved permissions with per-request enforcement (no JWT-claim trust), refresh rotation/blacklisting plus revocation on password change, PBKDF2 salted password storage, and a correctly hardened production configuration (HTTPS redirect, secure/HttpOnly/Lax session cookie, CSRF on admin, explicit CORS, DENY/nosniff headers — all wire-verified).

Findings: 13 registered items — 3 fixed (SEC-01, SEC-02 in this phase; SEC-03 in Phase 4 and retest-verified here), 1 High open (Django 5.0 end-of-life, SEC-04), 2 Medium open (login throttling SEC-05, supervisor baseline policy SEC-06), and the rest Low/Info hardening or accepted-risk items. No Critical vulnerabilities were found; no authentication bypass, injection, XSS execution, or cross-user data access was achieved in any probe.

## 2. Vulnerability register

### SEC-01 — Insecure DEBUG/SECRET_KEY defaults [Medium] [FIXED in Phase 7]
- Component: backend/config/settings.py.
- Description: SECRET_KEY fell back to a publicly known dev string and DEBUG defaulted to True when the env vars were unset — a deployment that forgot either variable would run in debug mode with a known signing secret (Render sets both correctly today, so this was misconfiguration fragility, not a live exposure).
- Reproduction: settings read; manage.py check --deploy in local env previously showed W009/W018.
- Fix: DEBUG now defaults to False; when DEBUG=False the app refuses to start (ImproperlyConfigured) unless DJANGO_SECRET_KEY is set, at least 20 chars, and not one of the known dev/placeholder values. The dev fallback is reachable only with DEBUG=True (local .env.example explicitly sets DJANGO_DEBUG=True for the documented quickstart).
- Retest: DJANGO_DEBUG=false with a short secret → startup aborts with the ImproperlyConfigured message; with a long dummy secret → check --deploy reports only SEC-11 (HSTS preload advisory); normal local check passes.

### SEC-02 — Garbage boolean filters silently returned unfiltered results [Low] [FIXED in Phase 7]
- Component: backend/apps/core/filters.py (new), wired as the DRF filter backend in settings; affects boolean filterset fields (users is_active).
- Description: django-filter's NullBooleanField cleans unrecognised strings (e.g. is_active=1 OR 1=1) to None, which the filter then treats as "no filter" — an is_active=false/true query with garbage returned ALL users including inactive ones. Verified live in the probe test before the fix (inactive user present in results). Not SQL injection (parameterized), but a silent-integrity failure of a security-relevant filter.
- Reproduction: GET /api/users/?is_active=1 OR 1=1 as admin returned inactive accounts too (test_boolean_filter_garbage_coerced_safely_no_injection, first run).
- Fix: StrictDjangoFilterBackend rejects present-but-None boolean params with a 400 envelope; valid true/false unaffected.
- Retest: regression test expects and gets 400 for garbage, 200+filtered for true; full suite green.

### SEC-03 — Inactive/deleted users could mint new access tokens via refresh [Medium] [FIXED Phase 4, retest-verified Phase 7]
- Component: POST /auth/refresh/ (stock SimpleJWT serializer never loaded the user).
- Evidence: Phase 4 TokenEdge tests reproduced 200s for inactive/deleted refresh; fix (ActiveUserTokenRefreshSerializer user-state pre-check) verified again in the 302-test suite. Access tokens minted pre-fix were unusable (per-request user checks), capping severity.

### SEC-04 — Django 5.0 series is end-of-life [High] [OPEN]
- Component: backend/requirements.txt (Django==5.0.9 and same-era pins).
- Description: Django 5.0 stopped receiving security patches in April 2025. pip check is clean and no currently-known exploited CVE was demonstrated against this deployment, but an unpatched framework accumulates unfixable risk. This is the highest-priority scheduled engineering work.
- Recommendation: upgrade to the current supported LTS (Django 5.2.x latest patch) with compatible DRF/SimpleJWT bumps as one reviewed change, full 302-test regression + build + smoke, then re-run deploy checks and this probe suite. Do not hot-swap pins untested.

### SEC-05 — No login throttling or lockout [Medium] [OPEN]
- Component: auth login endpoint (no DRF throttle classes/rates configured).
- Description: unlimited credential-guessing attempts per IP/account (mitigated only by password strength + generic errors). Per safety rules no guessing was performed against real accounts; absence is established from configuration plus Phase 4 repeated-login behaviour.
- Recommendation: scoped throttling on login (and refresh) — e.g. AnonRateThrottle with a per-IP rate and a stricter per-account failure counter in cache (5 failures/5 min → 429 with envelope), tuned so legitimate shared-office NAT users are unaffected; add tests. Owner decision on limits needed before implementation.

### SEC-06 — Supervisor baseline grants exceed the documented role matrix [Medium] [OPEN — policy]
- Component: accounts/roles.py BASELINE_PERMISSIONS + User.get_all_permissions (Phase 4 matrix, Note 1).
- Description: supervisors automatically receive own-leave filing, assigned-project visibility, and own worklog create/edit/delete via the every-user baseline, contradicting the README matrix (manager-level functions correctly deny — verified). Matches the recorded baseline design decision; contradicts the documented matrix. Either the README or the baseline scope should change (Q-03 from Phase 0, still unanswered).
- Recommendation: owner picks one source of truth; if supervisor must be attendance-only, restructure baseline application per role (additive union cannot subtract) with matrix tests updated deliberately.

### SEC-07 — No Content-Security-Policy header [Low] [OPEN]
- Component: Django middleware/settings (no CSP anywhere; wire-verified absence in Phase 7 curl checks).
- Description: clickjacking is covered (X-Frame-Options: DENY) and XSS execution was not achieved (React escaping), but a CSP would add defence-in-depth against future markup sinks. A safe policy needs care: the Vite dev preamble uses inline scripts, and avatar inline styles need style-src 'unsafe-inline'; production build has no inline module scripts.
- Recommendation: introduce a conservative production CSP (default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' plus the API origin when split-hosted; frame-ancestors 'none') via middleware or reverse-proxy, with browser regression in dev and prod builds. Do not copy-paste a strict policy untested.

### SEC-08 — Peer email addresses exposed in assignment/member payloads [Low] [OPEN]
- Component: UserSummarySerializer (email included) embedded in project assignments, attendance, worklogs.
- Description: any user who can see a project/assignment can enumerate member work emails. Internal work addresses are low sensitivity, but the data-minimisation question is legitimate (characterisation test pins current contract).
- Recommendation: drop email from UserSummarySerializer if the UI does not need it there (full user serializer still serves admin user management); update frontend expectations. Owner call — listed, not changed unilaterally.

### SEC-09 — JWTs stored in localStorage [Low] [OPEN]
- Component: frontend/src/api/client.js token storage.
- Description: script-readable tokens raise the value of any future XSS to full session theft; current XSS surface is minimal (React escaping verified, no dangerouslySetInnerHTML, no third-party scripts). Long-term answer is an httpOnly refresh-cookie architecture (with CSRF design work); near-term discipline (audits, no raw-HTML sinks) is the mitigation. Access lifetime is already short (60m default).

### SEC-10 — Access token remains valid after logout until expiry [Info]
- Stateless JWT behaviour: logout blacklists the refresh token (verified), the access token works for up to its 60-minute lifetime. Accepted trade-off, documented; shortening access lifetime is the available lever.

### SEC-11 — HSTS preload not opted in [Info]
- Component: production settings (SECURE_HSTS_SECONDS is set when DEBUG=False; SECURE_HSTS_PRELOAD unset — the only warning in a clean deploy check with a long secret). HSTS itself is active in production configuration; preload submission is a one-way domain commitment — enable only when deliberately submitting the domain.

### SEC-12 — Limited authentication audit trail [Info]
- No failed-login/successful-login audit logging exists (only account reviewed_by/notes on business objects, updated_at timestamps, and Gunicorn/Django access logs on the platform — note access logs may contain query strings such as search terms; passwords travel only in POST bodies and are not logged by the app — verified statically, no sensitive logging found). Recommendation: structured auth-event logging (login success/failure, password changes, role/permission changes) shipped off-box if compliance ever requires it.

### SEC-13 — External DATABASE_URL TLS not enforced [Info]
- Component: settings dj_database_url.parse(DATABASE_URL, conn_max_age=60) without ssl_require. On Render the database is reached over the private network using the injected connection string (accepted), but an external DATABASE_URL without sslmode could fall back to plaintext depending on server negotiation. Recommendation: append sslmode=require (or pass ssl_require=True) whenever the DB host is not a private/localhost address.

## 3. OWASP Top 10 assessment (evidence per category)

- A01 Broken Access Control — PASS (no bypass found): full role matrix (Phase 4) + direct-API attack suite (Phase 6 E2E-07, Phase 7 mass-assignment tests): cross-user reads scoped 404, writes 403, approvals gated, set-password requires manage_roles (BUG-03 fix), system-role slug immutable (BUG-04), permission changes immediate per request. UI hiding is never the enforcement (all probes were direct API).
- A02 Cryptographic Failures — PASS with SEC-04 caveat: PBKDF2-HMAC-SHA256 salted hashes (verified: prefix, per-user salts, plaintext absent); passwords never serialised in API responses (tested); secrets env-only (static scan: no hard-coded secrets in app source; demo credentials exist only in the local seed command and dev-only login buttons, absent from the production bundle — Phase 1 scan reaffirmed); TLS enforced by redirect+HSTS in prod config (SEC-11/13 notes).
- A03 Injection — PASS: SQLi probes (search tautology/DROP TABLE, boolean/ordering filters, path IDs, login strings) all inert under parameterized ORM (the boolean-garbage integrity issue is SEC-02, fixed); stored/reflected XSS payloads (script/img-onerror in names, worklog descriptions, search terms) rendered as literal text in the browser with zero execution (no injected nodes, no dialogs, onerror flag unset); pickle content-type → 415; nested-object JSON → 400; static scan shows no string-built SQL (only constant SELECT 1 / PRAGMA cursor statements), no eval/exec/subprocess in app code.
- A04 Insecure Design — PASS: quota derived from approved ledger (cannot drift), approval-time rechecks under row locks, DB partial-unique pending correction, unique-per-day attendance/worklog constraints; race behaviour verified in Phase 6 E2E-09.
- A05 Security Misconfiguration — PASS after SEC-01 fix: prod-mode wire checks — HTTP→HTTPS 301 for all paths, X-Frame-Options: DENY, X-Content-Type-Options: nosniff, Referrer-Policy: same-origin, Cross-Origin-Opener-Policy: same-origin, explicit-origin CORS with credentials (disallowed origins get no ACAO; preflight 200), csrftoken cookie Secure+Lax, sessionid cookie HttpOnly+Secure+Lax (2-week max-age), admin POST without CSRF token → 403, unknown /api/ paths → JSON 404, error bodies contain no tracebacks (tested). Residuals: SEC-07 (CSP), SEC-11 (preload). Local DEBUG=true technical pages exist only in dev mode by design.
- A06 Vulnerable and Outdated Components — PARTIAL: npm audit 0 vulnerabilities and pip check clean (Phase 1, lockfiles pinned), frontend build clean — but SEC-04 (Django EOL) is the standing High item.
- A07 Identification and Authentication Failures — PASS with SEC-05/SEC-10 notes: generic identical login errors (unknown user = wrong password = inactive, all "Invalid username or password." — tested), password validators (length ≥8, similarity, common, numeric), JWT HS256 with rotation + blacklist-after-rotation + revocation on password change (Phase 2), alg=none / wrong-key / payload-swap forgeries all 401 (Phase 7 tests), expiry + refresh-recovery verified, no self-service reset endpoint (admin-mediated reset only, manage_roles-gated), session fixation n/a for JWT API; Django admin sessions use secure HttpOnly cookies + CSRF.
- A08 Software and Data Integrity Failures — PASS: no unsafe deserialization surface (pickle rejected, JSON/form/multipart parsers only), no file-upload endpoints (multipart stray-file probe → 400, nothing persisted; no FileField in models), no migration drift, updates atomic where it matters (approvals).
- A09 Security Logging and Monitoring Failures — PARTIAL (SEC-12): no passwords/tokens in logs (static grep), sanitised error envelope; no dedicated auth audit trail.
- A10 SSRF — PASS (no surface): the backend makes no outbound HTTP calls and accepts no user-supplied URLs to fetch (integration inventory, Phase 0/1); nothing to probe.

## 4. Retest summary

Phase 7 probes: 22 tests (SQLi 6, XSS-as-data 3, unsafe input 3, token forgery 3, password storage 2, auth errors 1, mass assignment 2, sensitive data 2) — first run exposed SEC-02 (1 failure) plus 2 test-authoring errors (timezone.utc removal in Django 5), both corrected; after the StrictDjangoFilterBackend fix the module is 22/22 green. SEC-01 verified by subprocess startup checks (short secret aborts; long secret passes deploy check with only the SEC-11 advisory). SEC-03 fix from Phase 4 retest-verified in the full run. Live wire checks (301 redirect, headers, cookie flags, CSRF 403, CORS) and browser stored-XSS checks all pass as detailed in §3. Complete suite: 302 tests OK.

## 5. Prioritised recommendations

1. SEC-04: plan the Django 5.2 LTS upgrade (own change, full regression) — the only High item.
2. SEC-05: login throttling with owner-chosen limits.
3. SEC-06/Q-03: decide supervisor baseline scope; align README or code.
4. SEC-07: add a tested production CSP.
5. SEC-08/09/12/13: data-minimisation (summary email), token-storage architecture (long-term), auth audit logging, DB TLS enforcement for external hosts — schedule opportunistically.
