# Attendly — API TEST EXECUTION REPORT  (Phase 3)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System |
| Phase executed | Phase 3 — API and Integration Testing |
| Date | 2026-12-21 |
| Inventory | API_INVENTORY.md (73 method+path rows: method, URL, auth, required permission, params/body, expected response/code) |
| Automation | Django APIClient through the full middleware stack (tests_phase3 modules) + a live HTTP smoke against a real runserver on a throwaway database. No production calls; no destructive operations outside isolated test DBs. |
| Companion | INTEGRATION_FAILURE_REPORT.md (failures/bugs) · BUG_REPORT.md (Phase 2) · ROLE_PERMISSION_MATRIX.md (Phase 4) |

## 1. Results summary

- New Phase 3 tests: 54 (core 20, accounts 8, attendance 7, leaves 7, projects 6, worklogs 6), supplementing the 190 Phase 1+2 tests that already exercise most endpoints positively (279 total executed this phase across Phases 2–4 suites: 190 + 54 + 35 = 279, all passing — see §4).
- First Phase 3 run: 54 tests, 3 errors — 1 test-authoring bug (health .data on a plain JsonResponse) and 2 confirmations of BUG-08 (unknown /api/ paths returned HTML 404). Fixed and re-verified (core module 20 OK; live smoke unknown-path check passes).
- Live HTTP smoke (prod-shaped: DEBUG=false, SSL-redirect disabled locally only because a plain runserver cannot terminate TLS; temp SQLite DB migrated fresh, seeded, exercised, destroyed): 15/15 PASS — health, CORS simple + preflight, login, Bearer /me, full attendance clock flow (check-in → break-in → break-out → check-out), today persistence, invalid-JSON 400 envelope, unknown-path JSON 404, anonymous 401.
- Endpoint coverage: every inventory rowgroup was executed positively and negatively (auth/method/missing-resource) in Phases 2–4 combined; §3 is the per-endpoint evidence map. No endpoint is untested at API level; browser-per-page execution remains for a later UI phase.

## 2. Automation map (new Phase 3 modules)

| File | Tests | Focus |
|---|---|---|
| backend/apps/core/tests_phase3.py | 20 | Anonymous matrix over 32 endpoint instances (all 401), garbage/tampered/expired tokens, session-only client rejected, invalid JSON → 400 envelope, wrong types → 400, invalid/non-numeric IDs → 404 envelope, invalid methods → 405, unknown /api/ paths → JSON 404 (BUG-08), pagination envelope/navigation/cap/fallback/beyond-last-404, CORS simple+preflight+disallowed, health/root/admin smoke, slash-less POST creates nothing |
| backend/apps/accounts/tests_phase3.py | 8 | PUT user full update + missing-required 400, detail gating (employee 403 even self), /me/ anti-escalation, list filters/search/is_active, PUT role, delete unused custom role, role detail + permissions grouping |
| backend/apps/attendance/tests_phase3.py | 7 | PUT record full update (+break recompute) and missing-date 400, DELETE admin-only with DB removal, detail scoping (404 self-scope), duplicate API check-in single row, correction approval rollback (failed approval leaves attendance unchanged + correction pending), correction detail scoping |
| backend/apps/leaves/tests_phase3.py | 7 | PUT leave persists, PUT approved → 400, detail/balance scoping, current-endpoint write → 405, approval persistence (attendance rows survive cancel attempt), status filter exactness, admin balance sweep skips inactive users (DB-asserted) |
| backend/apps/projects/tests_phase3.py | 6 | PUT project persists + missing-name 400, detail/assignments scoping (404), employee delete 403, assign default role Member, user-delete cascades assignments while project survives |
| backend/apps/worklogs/tests_phase3.py | 6 | PUT full update persists (hours persisted as 6.50), missing-description 400, detail scoping, cross-user PUT rejected with row unchanged, wrong types (hours/project/date) 400, project/month filters + ordering |

## 3. Endpoint coverage report

Legend: P2 = covered positively/negatively in Phase 2 tests_phase2 + original suites; P3 = Phase 3 tests_phase3; P4 = role-matrix direct attacks (Phase 4). "All X" means every method on that resource was executed.

| Endpoint group | Methods | Positive | Negative (401/403/404/405/400) | DB state asserted |
|---|---|---|---|---|---|
| auth/login, refresh, logout, me, change-password | POST/GET/PATCH | P2+P3+P4 (incl. rotation, multi-session) | P3 anonymous/tampered/expired matrix; P4 malformed headers, inactive/deleted | Token blacklist rows (rotation/logout/revocation) |
| users + set-password | GET/POST/PUT/PATCH/DELETE | P2+P3 | P3 detail 403s, P4 cross-role attacks | Create/update/delete/inactivation persisted; cascades |
| roles + permissions | GET/POST/PUT/PATCH/DELETE | P2+P3 | P4 system-slug/in-use deletes, 405 on POST permissions | Role rows/permissions applied immediately (P4) |
| attendance records + today + clock actions | GET/POST/PUT/PATCH/DELETE + 4 actions | P2+P3 (+live smoke) | P3 404 scoping, PUT missing date, duplicate check-in | Totals/status/source; single-row uniqueness; rollback case |
| attendance corrections + summary + approve/reject | GET/POST/DELETE + 2 actions (PUT/PATCH 405) | P2+P3 | P3 scoped 404s, P4 unauthorized approvals | Attendance linkage, pending preserved on failed approval |
| leaves + approve/reject | GET/POST/PUT/PATCH/DELETE + 2 actions | P2+P3 | P3 PUT-approved 400, scoped 404s | on_leave rows, derived balances, soft-cancel status |
| leave-balances + current | GET/PUT/PATCH (POST/DELETE 405) | P2+P3 | P3 scoped 404s, 405s | Entitlement/adjustment bounds, sweep excludes inactive |
| projects + assignments/assign/unassign/available-users | GET/POST/PUT/PATCH/DELETE + 3 actions | P2+P3 | P3 scoped 404s, employee delete 403 | Assignment rows (reactivate same row), cascade on user delete, delete blocked with worklogs |
| worklogs | GET/POST/PUT/PATCH/DELETE | P2+P3 | P3 cross-user PUT (row unchanged), wrong types | Hours/description persisted, owner preserved under spoof attempts |
| dashboard/summary | GET (POST 405) | P2 | P3 405 + anonymous 401 | Aggregates reconciled (P2) |
| health, root, admin | GET | P3 (+live) | anonymous health 200 by design; admin 302 | — |

Not covered by design in Phase 3: browser rendering per page (loading spinners are verified statically in §5; visual/interactive execution belongs to a UI phase), production endpoints (read-only probes unchanged from Phase 0 TC-PROD), and concurrency races (needs isolated-copy parallel probes, Phase 5+ candidate).

## 4. Execution log

| Run | Scope | Result |
|---|---|---|
| P3-R1 | All tests_phase3 (54) | FAILED errors=3 (health .data test bug ×1; unknown-/api/ HTML-404 bug ×2 = BUG-08) |
| P3-R2 | apps.core.tests_phase3 after handler404 fix (20) | OK |
| P3-R3 | Live HTTP smoke v1 (DEBUG=true) | Flow checks passed; CORS checks appeared to fail due to smoke header-case lookup (headers are lowercase on the wire — confirmed by curl) and unknown-path returned Django technical HTML under DEBUG=true (expected Django behaviour; custom handler404 applies with DEBUG=false, as in the test runner and production) |
| P3-R4 | Live HTTP smoke final (DEBUG=false, SSL-redirect off locally, temp DB destroyed) | 15/15 PASS |
| P3-R5 | curl header inspection (live server, DEBUG=false) | Simple + preflight responses carry access-control-allow-origin/credentials/methods/headers/max-age — CORS verified on the wire |
| P3-R6 | Complete backend suite (Phases 2+3+4 cumulative) | Ran 279 tests — OK, exit 0 |

## 5. Frontend–backend integration audit (static contract check + live equivalents)

- URLs: client.js baseURL = VITE_API_URL or (DEV ? http://127.0.0.1:8000/api : /api). Every page call (audited call-site by call-site) uses trailing-slash /api-relative paths that resolve in urls.py; SPA deep links are served by the catch-all in production. Slash-less POST was integration-tested to create nothing (characterisation; FE always sends slashes).
- Auth headers: request interceptor attaches Bearer access from localStorage; response interceptor single-flight-refreshes on 401 (login excluded), retries once, redirects to /login when refresh fails. Backend rotation returns a fresh refresh token (verified P2/P4), so setTokens stores both; a refresh response without a refresh field would strand the old (blacklisted) token — not reachable with current ROTATE_REFRESH_TOKENS=true (noted, not a defect today).
- Payloads (FE → serializer fields, all matched): login {username,password}; change-password {current_password,new_password}; users {…role id, password on create}; set-password {new_password}; roles {name,slug,description,permission_ids}; attendance manual {user_id,date,check_in,check_out,break_in,break_out,…} with isoFromLocal +05:45 offsets; clock actions empty POSTs; corrections {date,requested_check_in/out,reason} + review {note}; leaves {leave_type,start_date,end_date,half_day_period,reason} + review {note} + balance adjust {adjustment_full_days,adjustment_half_days as Number} (backend bounds now 400 out-of-range input, surfaced as form error); projects {code,name,…,manager_id} + assign {user_id:Number, project_role}; worklogs {project_id,date,hours,description[,user_id]}. No FE call sends a field the backend rejects as unknown (DRF ignores unknown fields on some serializers, errors on type mismatches — none found in audit).
- Response parsing: paginated lists consumed via useList (array-or-{results,count} tolerant — covers bare-array endpoints assignments/available-users and {results} permissions/dashboard objects); detail objects consumed field-by-field with null guards on Dashboard (data || {} + section fallbacks). Known shape variety is catalogued as SA-16 (documented contract, clients cope).
- Error handling: backend envelope {detail, errors{field:[msg]}} maps cleanly onto getErrorMessage()/fieldErrors() used by every form (fields-first, form fallback). Object-level service errors arrive as detail strings (e.g. quota, already-checked-in) and render as toasts/form errors. Unmapped /api/ paths now also return the envelope (BUG-08).
- Loading behaviour (static): AuthProvider FullScreenLoader until /me/ resolves; useList/useGet expose loading/error/reload; buttons disable with spinners during mutations (saving/actionLoading/submitting patterns per page); EmptyState for empty lists. Live timing/UX behaviour was smoke-equivalent only (HTTP), not browser-visual — deferred to a UI phase.
- CORS: explicit origins (localhost:5173 + 127.0.0.1:5173 defaults, Render URL auto-added in prod), credentials allowed, DEBUG-only any-localhost-port regex. Verified three ways: APIClient tests (allowed echoed, disallowed absent, preflight 200 + methods), live curl (lowercase wire headers present), live smoke (simple + preflight pass).
- CSRF: the API authenticates by JWT only (session cookies are ignored — session-only client POST returns 401, tested), so no CSRF token is required for API calls and none is sent by axios; Django admin keeps session+CSRF. CSRF_TRUSTED_ORIGINS derives from HTTPS CORS origins for the separately-hosted-frontend case. No CORS/CSRF errors observed in any test or live check.

## 6. Bugs found in Phase 3

One product bug: BUG-08 unknown /api/ paths returned HTML 404 (now JSON envelope) — see INTEGRATION_FAILURE_REPORT.md. Everything else Phase-3-specific was test-harness or smoke-script defects (health .data access, header-case lookup, DEBUG technical-404 expectation, HTTP→HTTPS redirect following), each corrected and re-verified; they are documented in the failure report so the evidence trail is honest. No other integration failures remain: 279/279 backend tests and 15/15 live smoke checks pass.
