# Attendly — END-TO-END TEST EXECUTION REPORT  (Phase 6)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System |
| Phase executed | Phase 6 — Functional and End-to-End Testing |
| Date | 2026-12-21 |
| Method | Real browser journeys (in-app Chromium, Vite dev on :5175 + Django on :8000) against a throwaway SQLite database with dedicated e2e_* test users created for this phase; every scenario triple-verified: browser UI state + API responses (in-page fetch) + direct DB queries on the temp database. No production data, credentials, or employees were used; the temp DB and servers were deleted/stopped afterwards. |
| Bug references | FE-02 (Phase 5, error-message envelope — not re-triggered here), SA-08/F-09 (checked-in-only Present semantics — pinned in S2/S3), ROLE_PERMISSION_MATRIX Note 1 (supervisor baseline — pinned in S7). No new product bugs were confirmed in Phase 6 (see §3 harness notes). |

## 1. Scenario results

### E2E-01 — New user workflow (Brief Scenario 1) — PASS
Steps: admin logs in via UI → Users → create e2e_newhire (role Employee selected in modal) → search finds the user → UI logout → newhire logs in via UI → dashboard + profile menu inspected.
Expected: user created with Employee role; login works; dashboard shows the new user's identity/role; profile shows email + employee code.
Actual: all confirmed — search returned e2e_newhire; dashboard greeting and user menu showed "E2E Newhire", role Employee, email e2e_newhire@e2etest.local, code EMP0006. DB check: user exists with role=employee. Evidence: UI assertions + DB query (code EMP0006).

### E2E-02 — Complete attendance workflow (Scenario 2) — PASS
Steps: e2e_emp1 logs in → Attendance → Check in → Start break → End break → Check out (all UI buttons) → API today record fetched → arithmetic verified.
Expected: one persisted record with all four timestamps; work = span − break.
Actual: all stamps present; span/break each floor to 0 minutes at real-time scale, so work=0, status=absent (sub-minute day — semantics pinned in Phase 2 TC-CALC); API arithmetic matched exactly. DB: single 2026-12-21 row, source=auto, in/out/break stamps stored in UTC with +05:45 rendering in API. Evidence: UI state transitions + API record + DB row.

### E2E-03 — Attendance restrictions (Scenario 3) — PASS
Steps/assertions: repeated check-in (API) → 400; check-out before check-in → 400; break-in before check-in → 400; duplicate break-in while open → 400; second break-in after break-out → 400 (one-break-per-day policy); missing check-out leaves record present/0-work (pinned semantics); different-date visibility: admin API-created yesterday record (480m) → employee month picker + API month filter lists it; timezone: server_time carries +05:45 and record date equals the Asia/Kathmandu business date (computed in-page via Intl).
Actual: every assertion passed. DB: emp2 today present/no-checkout, yesterday 480m present. Evidence: API statuses + UI month view + DB rows.

### E2E-04 — Missed attendance workflow (Scenario 4) — PASS
Steps: emp1 submits correction for −2d (UI modal, 09:00–17:00) → supervisor logs in → Reviews → adds note → Approves; emp1 relogs and sees Approved; API shows attendance 480m source=correction for that date. Reject path: emp1 submits −3d → supervisor Rejects with note → emp1 sees Rejected; API confirms no attendance row for −3d.
Actual: both paths pass end-to-end. DB: correction (−2d) approved with attendance link; correction (−3d) rejected with attendance=None. Evidence: UI statuses + API + DB linkage.

### E2E-05 — Project assignment workflow (Scenario 5) — PASS
Steps: manager creates "E2E Project Alpha" (E2E-ALPHA) via UI → opens detail → Assign modal selects e2e_emp1 → member listed on detail; emp1 logs in → project appears in his list → Work Logs create on that project (today, 3h, unique description) → row visible; manager/API relationships verified.
Actual: assignments API returns member e2e_emp1; worklogs API returns emp1's 3.00h log on the project; DB-backed by the same rows. Evidence: UI lists/detail + API relationship payload.

### E2E-06 — Leave workflow (Scenario 6) — PASS (one harness artifact, see §3)
Steps: emp1 checks balances (full 1/half 1) → requests full-day (+1d), half-day (+2d, first half), extra (+3..+5d) via UI → pendings do not consume quota (API still 1/1) → admin approves full, approves half, rejects extra via UI approvals → balances become full 0/half 0 (used 1/1), tomorrow's attendance is on_leave (source=leave), statuses approved/approved/rejected → emp1 attempts another full-day → UI error "Insufficient full-day leave for 12/2026: 0 day(s) available, 1 requested."
Actual: all confirmed via UI + API (balances, statuses, on_leave row). Evidence: balance payloads before/after, leave list statuses, attendance row. The half-day date anomaly during automation (record initially dated today) was traced to test-harness targeting (the field is labelled "Date" in half-day mode, and the fill tool does not fire a React-visible input event on date segments); re-driving the same flow with the correct label + native-setter input event produced the correct +2d record — product behaviour verified correct, no defect logged against the app.

### E2E-07 — Role restriction workflow (Scenario 7) — PASS
Steps: direct API attacks with per-role tokens + UI direct-URL checks: employee approves correction (403) and own leave (403); supervisor manual attendance create (403), leave approve (403), project create (403), delete other's worklog (404 scoped, log intact for manager afterwards); manager reads other's attendance (404); employee /users UI redirect. Full matrix in ROLE_PERMISSION_MATRIX.md (Phase 4, re-verified here with dedicated e2e accounts).
Actual: every attack denied/scoped as expected; no cross-user data exposed or mutated. Evidence: status codes per attack + post-attack intactness check (manager still reads the worklog, 200).

### E2E-08 — Data consistency (Scenario 8) — PASS (woven through E2E-01..07)
Every scenario cross-checked three layers: rendered UI text/state, API payloads (today record, corrections, project assignments/worklogs, balances, leave statuses), and direct DB rows (attendance stamps/totals, correction→attendance FK link, assignment/worklog FKs, leave-derived balances, on_leave rows). No divergence between layers was observed in any scenario.

### E2E-09 — Realistic multi-user workflow (Scenario 9) — PASS
Steps (in-page parallel fetches with per-role tokens): create e2e_par1/par2 via admin API → simultaneous check-ins for both (both 200, one DB row each) → five rapid duplicate check-ins for par1 (all 400; DB today-count stays 1 — exactly one success overall) → correction approval race supervisor-vs-admin on the same pending correction (one 200, one 400; final status approved, single attendance row) → leave quota race: two pending full-days in the same future month approved in parallel (one 200, one 400; DB next-month usage exactly (1,0), balance never negative) → conflicting worklog edits manager-vs-employee in parallel (both 200, no 500; final description is one of the two edits — last-wins, no optimistic-locking conflict surfaced).
Actual: all concurrency invariants held (uniqueness, single-winner approvals, quota integrity). Evidence: status arrays + DB counts/usage after the races.

## 2. Execution environment and hygiene

- Dedicated users only: e2e_admin (superuser), e2e_supervisor, e2e_manager, e2e_emp1, e2e_emp2, e2e_newhire (created in-flow), e2e_par1/par2 (created in-flow). Passwords existed only in the throwaway seed/run scripts and are not reproduced here.
- Isolation: fresh temp SQLite DB (migrated + seeded in-script), Vite on :5175 (dev port 5173 belongs to an unrelated pre-existing app and was not touched), backend on :8000 --noreload with the temp DB. Teardown: servers stopped, temp DB/scripts deleted, browser tab closed (verified ports free).
- No code changes were needed in Phase 6: no confirmed product defects. (Phase 5 fixes were already in the tree; frontend build and Django check re-verified green during teardown.)

## 3. Harness artifacts encountered (not product defects)

1. Half-day leave date automation: in half-day mode the field label is "Date", not "Start date" — targeting the wrong label left the default (today) in place on the first attempt. Re-driven with the correct label + native-setter input event: record dated correctly. The browser fill tool also does not reliably fire React-visible input events on segmented date inputs (DOM value changed, React state did not) — the evaluate native-setter path is the reliable driver for date fields in this harness; product behaviour with real keyboard input is standard controlled-input handling and was verified equivalent via the setter path.
2. Duplicate check-in count in E2E-09 was initially asserted against a mis-sequenced expectation (the distinct-users step had already consumed par1's one successful check-in); corrected assertion (exactly one success overall, DB count 1) passes — the protection itself behaved correctly throughout.
3. Shared browser profile carried a pre-existing admin session into the first Phase 5/6 explorations; storage was cleared per role journey thereafter (noted for reproducibility).

## 4. Verdict

All nine scenarios PASS end-to-end across UI, API, and database layers, including restriction, quota, race, and cross-role checks. Attendly's core business workflows — onboarding, attendance/breaks, corrections, projects/worklogs, and leave with approvals — function coherently for multiple simultaneous users with no data inconsistency observed. Remaining known items are the carried register items (SA-05 framework upgrade, Q-01..Q-03 policy answers, SA-22 modal focus, SA-27 throttling) — none blocks functional use, and none was regressed by this phase.
