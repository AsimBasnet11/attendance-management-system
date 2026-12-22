# Attendly — PRODUCTION READINESS CHECKLIST  (Phase 10)

Decision context: NOT APPROVED FOR PRODUCTION (current deployed build). The release candidate (local working tree) is approvable-with-known-limitations once the P0 items below are evidenced. Checkboxes are for the owner/release engineer.

## P0 — must clear before approval flips
- [ ] PROD-01: query prod DB for demo accounts (admin/supervisor/manager/emp01…); delete or rotate any that exist; confirm result in writing. (QA cannot verify — no prod DB access; do not test by logging in.)
- [ ] PROD-03: review the accumulated local diff (Phases 1–8 fixes + tests), commit, and deploy to Render; confirm the deploy succeeded in the Render dashboard.
- [ ] Re-run the Phase 9 read-only probe set against the new build and record: no demo buttons on login page, unknown /api/ → JSON 404, favicon 200, clean login error text (empty-body POST 400 envelope), lazy chunks served, health OK warm + note cold-start time.
- [ ] Authenticated smoke on the new build with dedicated test accounts (create e2e_* accounts in prod or a staging clone): login→dashboard→clock in/out→break→worklog→leave request→supervisor approve, then delete/ignore test data per agreement. (Phase 6 script is reusable as-is.)

## P1 — required for APPROVED WITH KNOWN LIMITATIONS sign-off
- [ ] PROD-02: bind matriflow.onrender.com (recreate service under that name or custom domain) OR officially retire it and fix every published link to the legacy hostname.
- [ ] SEC-04: schedule Django LTS upgrade (5.2.x) as the next release after this deploy; track as the single High residual.
- [ ] SEC-05: choose login throttle limits; implement + test (Phase 7 suite extension).
- [ ] SEC-06/Q-03: decide supervisor baseline scope; align README matrix or code accordingly; update ROLE_PERMISSION_MATRIX expectations.
- [ ] Render dashboard: confirm Postgres plan + expiry date (free DB expires 30 days after creation), service plan/CPU, and enable log access (scoped API token) for the follow-up log review (500s, DB errors, restarts).

## P2 — schedule opportunistically (known limitations register)
- [ ] SEC-07 CSP header (tested conservative policy, dev+prod regression).
- [ ] SEC-08 summary-email minimisation decision; SEC-09 token-storage architecture (long-term); SEC-13 DB TLS enforcement for external URLs.
- [ ] SA-14 balances sweep already bulk-optimised; consider removing GET side-effect entirely.
- [ ] SA-16 API envelope standardisation (documented contract meanwhile); SA-17 duplication refactors; SA-18 wire MAX_WORKLOG_HOURS + remove/implement LATE_AFTER; SA-19 /me/ transient-error handling; SA-20 correction soft-cancel (+migration); SA-21 dead FE exports; FE-04 modal focus trap; SA-23 env docs; SA-24 media config removal.
- [ ] Policy answers: Q-01 threshold 420 vs 480, Q-02 break policy, Q-05 weekend leave counting, Q-06 half-day on_leave semantics, Q-08 overnight shifts, Q-11 reporting labels — record decisions against pinned current behaviour.
- [ ] Staging parity: Postgres + Gunicorn staging service; rerun Phase 8 load harness there before any capacity claims; add coverage.py + lint gates (SA-29) in a tooling change.

## Verification artefacts available
305-test backend suite (manage.py test) · frontend build · Phase 5/6/10 browser journeys · Phase 8 load results (10,961 requests, 0 errors) · Phase 9 probe set (re-runnable read-only script behaviour documented in PRODUCTION_SMOKE_REPORT.md) · this checklist's P0 re-smoke after deploy.
