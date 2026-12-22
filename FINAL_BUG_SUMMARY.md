# Attendly — FINAL BUG SUMMARY  (Phase 10 consolidated register)

Severity scale: Critical = prevents safe/correct use or compromises data/accounts. High = major functionality/security issue. Medium = significant with workaround. Low = minor/cosmetic. Info = accepted/documented behaviour.
Status key: FIXED (local candidate, regression-tested — note nothing is deployed yet, see PROD-03) · OPEN · POLICY (owner decision needed) · INFO (accepted/documented).

## Fixed in the release candidate (verified by rerun in Phase 10 — full suite 305 OK)

| Canonical ID (aliases) | Sev | Title | Fix evidence |
|---|---|---|---|
| BUG-01 (F-01/SA-07) | Medium | Dashboard leave balance ignored approved usage | attach_usage in dashboard; core Phase 2 regression test |
| BUG-02 (F-06/SA-08) | Medium | Manual break edits could never reduce break total | Serializer reset on pair edit; Phase 2 test |
| BUG-03 (F-12/SA-09) | Medium | change_user-only role could reset superuser password | set-password now requires manage_roles (+FE gate); Phase 2 test |
| BUG-04 (SA-11) | Medium | System-role slug writable via API | Slug immutable for system roles; Phase 2 test |
| BUG-05 (SA-12) | Medium | Leave adjustments/entitlements unbounded | Bounded ±366 / 0–366; Phase 2 test |
| BUG-06 (F-08/SA-27a) | Medium | Password changes did not revoke refresh tokens | Blacklist outstanding refresh on change/reset; Phase 2 tests |
| BUG-07 | Low | Invalid month on balances list silently unfiltered for employees | Validation for all callers; Phase 2 test |
| BUG-08 | Low | Unknown /api/ paths returned HTML 404 | handler404 JSON envelope; Phase 3 tests + live prod-mode check |
| FE-01 | Low | Favicon 404 on every page | public/favicon.svg + icon link; browser fresh-doc network clean |
| FE-02 | Medium | API detail errors rendered as Python ErrorDetail reprs in UI | Exception handler unwraps list detail; regression test + browser verify |
| FE-03 | Low | Form controls lacked label association | Field auto-id via useId/clone; month aria-labels; browser verified labels=1 |
| SA-01 | High | Demo credentials shipped in prod bundle/login UI (local) | Dev-only gate; prod bundle scan clean (Phase 1) — LIVE copy is PROD-01 below |
| SA-02 | Medium | int(user_id) → 500 on malformed PATCH (attendance/worklogs) | Guarded parsing → 400; permanent Phase 2 tests |
| SA-03 | Low | Unused frontend imports (5) | Removed; AST/text scan clean |
| SA-04 | Low | Unused backend imports (13) | Removed; AST scan clean (intentional signals import retained) |
| SEC-01 (SA-06) | Medium | Insecure DEBUG/SECRET_KEY defaults | DEBUG defaults False; prod-mode secret guard; subprocess verified |
| SEC-02 | Low | Garbage boolean filter silently unfiltered (inactive leak) | StrictDjangoFilterBackend → 400; Phase 7 test |
| SEC-03 (VULN-01) | Medium | Inactive/deleted users could mint tokens via refresh | Active-user check in refresh serializer; Phase 4 tests |
| PERF-01 (SA-15) | Medium | Leave-balances list N+1 (153 queries) | Prefetch approved requests + bulk sweep → 5 queries; query-count test |
| PERF-02 | Low | Monolithic 372KB JS bundle | Route lazy-loading; main 274KB, per-page chunks |

Fixed count: 20 grouped items (2 High-equivalent security items among them: SA-01 local, SEC-03). None is deployed yet — production still runs 73f1e9e (PROD-03).

## Open issues in the release candidate

| ID | Sev | Title | Next action / owner |
|---|---|---|---|
| SEC-04 (SA-05) | High | Django 5.0 end-of-life (no security patches since Apr 2025) | Planned upgrade to supported LTS + regression (own change) |
| SEC-05 (VULN-03) | Medium | No login throttling/lockout | Owner picks limits; implement scoped throttle + tests |
| SEC-06 (VULN-04/Q-03) | Medium | Supervisor baseline exceeds documented matrix (own leave/projects/worklogs) | Owner decides: update README or restructure baseline |
| SA-14 | Low | Balances list GET still sweep-creates rows (now bulk, 1 INSERT) | Consider explicit ensure on current/approve paths only |
| SA-16 | Low | Inconsistent list envelopes (bare arrays vs paginated) | Documented contract; standardise only under API change |
| SA-17 | Low | Duplicated logic (review serializers, FE route/perm lists, MeSerializer) | Refactor opportunistically |
| SA-18 | Low | Dead settings LATE_AFTER / MAX_WORKLOG_HOURS ignored (hard-coded 24) | Wire MAX_WORKLOG_HOURS into validators; use or remove LATE_AFTER |
| SA-19 | Low | AuthContext clears tokens on any /me/ failure (transient errors log users out) | Only clear on 401; retry state otherwise |
| SA-20 | Low | Correction cancel hard-deletes (vs leave soft-cancel) audit inconsistency | Soft-cancel status + migration, or document |
| SA-21 | Low | Dead frontend exports (fmtDateShort, dateFromIso, addDays, humanize) | Delete or declare utility API |
| FE-04 (SA-22) | Low | Modal focus not moved/trapped on open (Escape/Tab work) | Focus-trap improvement as own change |
| FE-05 | Low | Bare toolbar search inputs rely on placeholders (no labels beyond month fix) | Add aria-labels to search/filter inputs |
| SA-23 | Low | Operator env vars undocumented in .env.example (HSTS/SSL/FRONTEND_DIST_DIR) | Docs tidy |
| SA-24 | Low | MEDIA_* configured but unused (no uploads exist) | Remove or document as reserved |
| SEC-07 | Low | No Content-Security-Policy header | Tested conservative CSP with next deploy |
| SEC-08 | Low | Peer work emails in assignment/user-summary payloads | Owner data-minimisation call |
| SEC-09 | Low | JWTs in localStorage (XSS-dependent theft surface) | Long-term httpOnly-cookie architecture |
| F-09/Q-11 | Low | Checked-in-only counts Present/0m; dashboard present_days includes half-days | Owner confirms reporting semantics or relabels |
| SEC-10 | Info | Access token valid after logout until expiry (≤60m) | Accepted JWT trade-off; shorten lifetime if desired |
| SEC-11 | Info | HSTS preload not opted in (HSTS itself active) | Enable only with deliberate preload submission |
| SEC-12 | Info | No dedicated auth audit trail (logins/permission changes) | Structured auth logging if compliance requires |
| SEC-13 | Info | External DATABASE_URL TLS not enforced (sslmode) | Enforce sslmode=require for non-local hosts |
| SA-30 | Info | Logout with invalid refresh returns 200 (idempotent) | Documented; keep |
| Q-01/Q-02/Q-05/Q-06/Q-08/Q-14 | Policy | 420-vs-480 threshold; one-vs-many breaks; weekend leave counting; half-day full on_leave day; overnight shifts unsupported; prod URL/DB plan expiry | Owner answers recorded against current pinned behaviour |

## Production-only open issues (deployed build 73f1e9e)

| ID | Sev | Title | Status |
|---|---|---|---|
| PROD-01 | High (Critical if demo accounts exist in prod DB — unverified) | Demo login buttons + embedded credentials on live login page | Fix exists locally (SA-01); owner must check prod DB accounts now, deploy fix |
| PROD-02 | Medium | matriflow.onrender.com dead (edge 404, no service bound) | Owner Render action (recreate service/custom domain) |
| PROD-03 | Medium | Stale deploy: local Phases 1–8 fixes uncommitted/undeployed | Commit + deploy + re-smoke (Phase 9 probe set) |
| PROD-04 | Low | Unknown /api/ HTML 404s in prod (= BUG-08 undeployed) | Deploys with PROD-03 |
| PROD-05 | Low | Favicon 404s in prod (= FE-01 undeployed) | Deploys with PROD-03 |
| PROD-06 | Low | Free-tier cold start ~34s first hit | Plan decision (accept or upgrade) |
| PROD-07 | Low | No CSP header live (= SEC-07) | With next deploy if adopted |

Counts: Fixed (candidate) 20 grouped · Open candidate: Critical 0, High 1 (SEC-04), Medium 2 (SEC-05, SEC-06), Low 16, Info/policy 11 · Open prod-only: High 1 (PROD-01 conditional), Medium 2 (PROD-02, PROD-03), Low 3 (PROD-04/05/06-cold-start counted Low here as user-impacting latency; PROD-07 Low).
