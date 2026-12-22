# Attendly — INTEGRATION FAILURE REPORT  (Phase 3, with Phase 4 security addendum)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System |
| Phases | Phase 3 — API/Integration (primary); Phase 4 — Auth/RBAC failures appended as §3 |
| Date | 2026-12-21 |
| Environment | Isolated Django test DB (APIClient) + live runserver on a throwaway temp database (destroyed). No production systems contacted. |

## 1. Confirmed product bug (fixed)

### BUG-08 — Unmatched /api/ paths returned HTML 404 instead of the JSON error envelope [Low]
- Location: backend/config/urls.py (no handler404; serve_frontend raises Http404 for api-prefixed paths, Django rendered its default HTML page).
- Reproduction: GET /api/does-not-exist/ and /api/users/1/definitely-not-a-route/ with a valid token — expected {detail, errors} JSON (the envelope every DRF error uses and the frontend's getErrorMessage()/fieldErrors() parse), got HTML (JSON parsing failed in tests; live curl/smoke confirmed content-type text/html under DEBUG=false... under DEBUG=true Django shows its technical page instead — handler404 only applies with DEBUG=false, which is the test-runner and production mode).
- Impact: Low — the frontend never calls unknown paths in normal flows; a stale cached build or typo'd URL would surface raw HTML in a toast instead of a readable message. Contract inconsistency only.
- Fix: handler404 in config/urls.py returns JsonResponse {"detail": "Not found.", "errors": None} (404) for /api/ paths, plain "Not Found" otherwise.
- Verification: UnknownPathPhase3Tests (2 tests) pass; live smoke unknown-path check passes under DEBUG=false.

## 2. Phase 3 test/harness defects (not product bugs — corrected and disclosed)

- Health test used DRF-style .data on a plain JsonResponse (AttributeError). Fixed to .json(); health endpoint itself verified OK live and in tests.
- Live smoke v1 (DEBUG=true): CORS checks "failed" because the script looked up Title-Case header keys while the dev server sends lowercase wire names; curl inspection proved access-control-allow-origin/credentials/methods/headers present on both simple and preflight responses. Script fixed (case-insensitive lookup) and re-run clean.
- Live smoke v1/v2 (DEBUG=false): requests were 302-redirected HTTP→HTTPS by SecurityMiddleware (correct production posture); urllib followed the redirect into a plain-HTTP server (SSL wrong-version) and hung on shutdown of the venv-shim process tree. Smoke corrected: DJANGO_SECURE_SSL_REDIRECT=false for the local plain-HTTP run only (Render terminates TLS in production), redirect handler disabled, taskkill /T cleanup. Final smoke: 15/15 PASS, port verified free afterwards.
- Smoke summary print crashed on a results-type bug in v1; fixed in v2.

## 3. Phase 4 authorization failures (security — see SECURITY_TEST_REPORT.md for detail)

- VULN-01 (Medium, FIXED): inactive/deleted users' refresh tokens still minted new access tokens at POST /auth/refresh/ (stock SimpleJWT serializer never loads the user). Reproduced by TokenEdgePhase4Tests (2 failures). Fix: ActiveUserTokenRefreshSerializer pre-checks the token's user (exists + is_active) before rotation; wired as the refresh view. Note the minted access tokens were unusable (JWT authentication re-checks user state per request), so severity is Medium, not Critical.
- Characterisations pinned, not fixed: access token remains valid after logout until its own expiry (stateless JWT, ≤60m default; refresh is revoked); lowercase "bearer" scheme is rejected (SimpleJWT is case-sensitive; the React client always sends "Bearer"); supervisor baseline over-grant vs README (VULN-04 policy item in the security report).

## 4. Unresolved integration items (no failing tests; documented behaviours/risks)

| Item | Severity | Note |
|---|---|---|
| Health/root function views answer any HTTP method (POST /api/health/ → 200) | Low | Characterised; harmless for probes. Restrict with require_http_methods if strictness is wanted. |
| Slash-less POST (/api/roles) does not create (redirect/error) | Info | FE always sends trailing slashes; tested to create nothing. |
| Bare-array list endpoints (assignments, available-users) vs paginated envelope elsewhere | Low | SA-16; clients handle both; documented in API_INVENTORY.md. |
| Users page roles dropdown gated on add/change_user while /roles/ needs view_role/manage_roles | Low | A change_user-only custom role sees a 403 in the modal's role list (error state, no data exposure). Align FE gate with backend (role lists) in a tidy-up. (Set-password gate itself was aligned in Phase 2 BUG-03.) |
| SA-05 Django 5.0 EOL; SA-06 secret/DEBUG defaults; SA-18 dead settings (LATE_AFTER, MAX_WORKLOG_HOURS hard-coded 24) | High/Med/Low | Carried from Phase 1 register; unchanged by Phases 3–4. |
| Browser-visual integration (actual React rendering, loading UX timing) | — | Not executed; HTTP-level integration is fully green (279 tests + live smoke). Recommend a Playwright/manual UI pass as a later phase. |

## 5. Verdict

Integration failures remaining: none blocking. One Low product bug (BUG-08) fixed and verified live; the Phase 4 Medium token bug (VULN-01) fixed and verified. The complete backend suite (279 tests) passes, and frontend↔backend contract, CORS, auth-header, payload, and error-envelope behaviour are verified at API level and over real HTTP.
