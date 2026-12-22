# Attendly — SECURITY TEST REPORT  (Phase 4: Authentication & Authorization)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System |
| Phase executed | Phase 4 — Authentication and Authorization Testing |
| Date | 2026-12-21 |
| Method | Dedicated test accounts in the isolated Django test DB; direct API attacks with APIClient (real JWT logins for token tests, force_authenticate for role-matrix tests). No brute-force against real accounts, no DoS, no production access. 35 new tests (accounts 15 + core matrix 20), all passing after fixes. |
| Companion | ROLE_PERMISSION_MATRIX.md (capability matrix) · INTEGRATION_FAILURE_REPORT.md §3 (bug summaries) |

## 1. Authentication results

| Test area | Result |
|---|---|
| Valid login (username, email, whitespace-padded username) | PASS |
| Invalid password / unknown username / unknown email / empty or missing credentials / case-sensitive password | PASS (all 400, generic messages) |
| Logout (blacklists refresh; missing refresh → 400) | PASS |
| Session/token expiration (expired access → 401 then refresh-recovery; expired refresh → 401) | PASS |
| Invalid tokens (garbage, tampered signature, refresh-as-access, malformed Authorization headers: bare "Bearer", wrong scheme, raw token, trailing segment) | PASS (401) — lowercase "bearer" also 401 (characterised, VULN-06) |
| Repeated login / multiple simultaneous sessions | PASS — independent sessions; logging out one does not affect the other (verified) |
| Password change (wrong current, weak new, success → old password dead, new login works) | PASS (Phase 2 + Phase 4) |
| Password reset | No self-service reset endpoint exists (POST /auth/reset-password/, /forgot-password/, /password-reset/ all 404 — verified). The implemented reset path is admin set-password (manage_roles-gated after BUG-03). |
| Inactive users | Login 400; existing access 401; refresh now 401 (VULN-01 fixed) |
| Deleted users | Access 401; refresh now 401 (VULN-01 fixed) |
| Access token after logout | Still valid until own expiry (stateless JWT; refresh revoked) — VULN-02 (Info) |

## 2. Authorization results (direct API, no UI reliance)

Verified per ROLE_PERMISSION_MATRIX.md. Highlights:
- Cross-user isolation holds on every resource: other users' attendance/leaves/balances/worklogs/corrections are invisible (404 by queryset scoping) or denied (403) under direct API attack; tampering with another user's leave/worklog leaves the stored row unchanged (asserted in DB).
- Payload user_id spoofing: attendance manual create (403 without manage_attendance), leave create for another user (silently self-scoped unless approve_leave), worklog create for another user (silently self-scoped unless manage_worklogs) — no spoof succeeded.
- Approvals: only Supervisor/Administrator (corrections) and Administrator (leave) succeed; Employee/Manager/self-approval attempts are 403 (pending states preserved).
- Project assignment attacks by Employee/Supervisor are 403; Manager/Administrator succeed; assignment row semantics (reactivation) verified.
- Permission immediacy: role-permission removal and direct-grant restoration take effect on the very next request with the same access token (DB-resolved permissions, not JWT claims).
- Role administration: system-role slug immutable (BUG-04), system/in-use role deletion 400, custom-role lifecycle works.

## 3. Vulnerabilities / findings

### VULN-01 — Inactive/deleted users could still mint access tokens via refresh [Medium] [FIXED]
- Reproduction: login → admin deactivates (or deletes) the user → POST /auth/refresh/ with the still-valid refresh token returned 200 with fresh tokens (stock SimpleJWT TokenRefreshSerializer never loads the user). Reproduced by TokenEdgePhase4Tests.test_inactive_user_refresh_token_rejected and test_deleted_user_tokens_rejected. Access tokens minted this way were unusable (JWT authentication rejects inactive/deleted users per request), which caps severity at Medium; for deleted users rotation could also fail messily against FK-less outstanding rows.
- Fix: ActiveUserTokenRefreshSerializer (accounts/serializers.py) loads the token's user before delegating to stock validation and raises AuthenticationFailed unless the user exists and is_active; wired into POST /auth/refresh/ via RefreshView (accounts/views.py, urls_auth.py). Expired/blacklisted tokens still 401 through the stock path.
- Verification: both regression tests pass (401); rotation/multi-session/expired-refresh tests still pass; full suite 279 OK.

### VULN-02 — Access token remains valid after logout until expiry [Info]
- Refresh is blacklisted at logout (reuse → 401, verified), but the stateless access token works for up to JWT_ACCESS_MINUTES (default 60m). Standard JWT trade-off; the frontend mitigates operationally by discarding tokens locally. Shortening access lifetime or adding an access-denylist would be a policy change — documented, left as designed.

### VULN-03 — No login throttling / lockout [Medium] [OPEN]
- Repeated failed logins are unlimited (no DRF throttle classes configured). Per phase safety rules no credential-guessing was performed against any real account; the absence is established from settings + the multiple-successful-login tests. Recommendation: scoped DRF throttling on login/refresh (e.g. sustained-rate + burst) with tests. Owner decision on limits needed. (SA-27 remainder; the revocation half was fixed in Phase 2 BUG-06.)

### VULN-04 — Supervisor baseline over-grant vs documented matrix [Medium] [OPEN — policy]
- Supervisors receive the full self-service baseline (own leave filing/viewing, assigned-project visibility, own worklogs on assigned projects), contradicting README's matrix (Supervisor: no leave/projects/worklogs) while matching the recorded baseline decision and introducing no manager-level access (all restricted rows in the matrix deny correctly — verified). Phase 4 brief's restriction ("supervisors must not automatically gain restricted project work-log functionality") holds for restricted/manager functions; own-level log access via baseline is the open Q-03 policy conflict. No code change made pending the owner's answer; ROLE_PERMISSION_MATRIX.md Note 1 records the exact behaviour with test evidence either way.

### VULN-05 — Tokens stored in localStorage [Low] [OPEN]
- Any future XSS would expose access+refresh tokens. Current XSS surface is minimal (React escaping, no dangerouslySetInnerHTML, no third-party scripts observed). Long-term fix is an httpOnly-cookie architecture change; near-term discipline (audits, no raw HTML injection) is the mitigation. Unchanged from SA-28.

### VULN-06 — Authorization scheme is case-sensitive [Info]
- "bearer <token>" is rejected (401); only exact "Bearer" works. RFC 7235 schemes are case-insensitive, but the React client always sends "Bearer" (interceptor-verified shapes in Phase 3), so there is no user impact. Characterised by test; no change recommended.

## 4. Permission test suite status

New Phase 4 tests: accounts/tests_phase4.py (15: login edges 5, token edges 9, immediacy 1) + core/tests_phase4.py (20 matrix tests). First run: 35 tests, 4 failures — VULN-01 ×2 (fixed), lowercase-bearer expectation (characterised as VULN-06), immediacy test-instance caching artifact (test corrected to fetch fresh user instances, mirroring real per-request loading; the underlying immediacy property was then verified). Final: 35/35 pass; complete suite (Phases 1–4 cumulative) 279/279 pass, manage.py check clean, frontend build passes. Fixes this phase: ActiveUserTokenRefreshSerializer + RefreshView wiring (accounts serializers/views/urls_auth). No migrations required.

## 5. Residual risk statement

With VULN-01 fixed, no authorization bypass was found: every restricted endpoint denies under direct API attack from every insufficient role tested, cross-user data stays isolated, and permission changes propagate immediately. Residual items are policy/parameter decisions (VULN-03 throttling limits, VULN-04 baseline scope Q-03, VULN-02 access lifetime) plus the carried SA register items (SA-05 framework EOL upgrade remains the highest-priority scheduled work).
