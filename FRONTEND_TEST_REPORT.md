# Attendly — FRONTEND TEST REPORT  (Phase 5)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System (React 18 + Vite 7, frontend/) |
| Phase executed | Phase 5 — React Frontend Testing (browser automation, in-app Chromium) |
| Date | 2026-12-21 |
| Environment | Vite dev server on http://127.0.0.1:5175 (port 5173 was already occupied by an unrelated pre-existing app on this machine — it was not touched; Attendly was run on 5175 instead, which the dev CORS regex permits) + Django backend on 127.0.0.1:8000 against a throwaway seeded SQLite database (seed_demo on a temp file, deleted afterwards). Backend tests were re-run after frontend fixes: 280/280 OK; npm run build passes. |
| Accounts exercised | emp01 (Employee), supervisor, manager, admin (system roles from the temp seed) + a fresh API-created employee for the clock flow. The shared browser profile initially held a pre-existing admin session; storage was cleared before each role journey. |
| Viewport | 744px-wide window (tablet-class) for all journeys; no device-emulation/resize tool is exposed by the browser harness — see Limitations. |

## 1. Page-by-page results

| Route | Loads / content | Interactions verified in-browser | Verdict |
|---|---|---|---|
| /login | Renders branding, form, demo-account buttons (dev build only) | Invalid login shows error (clean text after FE-02 fix); empty submit blocked by HTML required validation; demo Employee button fills credentials (verified field values); valid login → dashboard | PASS |
| / (Dashboard) | Role-shaped content for Employee, Supervisor, Administrator; "Loading dashboard…" state observed before data | Supervisor Team snapshot section renders after load; employee dashboard shows own stats; no horizontal overflow at 744px (scrollWidth 729 ≤ innerWidth 744) | PASS |
| /attendance | Clock panel, my-history table, month picker | Month input set to 2026-01 filters/renders; emp01 seed-complete day state handled; fresh clock user: Check in → Start break → End break → Check out full button-state flow PASS; supervisor Team tab renders other users' records; admin manual-add modal (Employee select, date, check-in/out) creates a record (modal closes on success) | PASS |
| /corrections | Employee own list; supervisor review queue | Employee submits correction (2025-12-15, in/out, reason) → success; supervisor opens review for an API-seeded pending correction, adds note, Approves → approved feedback | PASS |
| /leave | Balance cards (full/half, used/available), my requests | Request modal: type=extra selectable; short reason → exact API message "Please describe the reason in at least 10 characters."; valid reason submits (toast); pending request cancelled via row Cancel + confirm; admin Approvals tab approves a pending request; admin balance Adjustment modal saves (+1 full) with feedback | PASS |
| /worklogs | My logs table; team tab for managers | Create modal: project preselected (first assigned project), date/hours/description set, save → row appears on a free (project,date) slot. Two initial failures were seed-data duplicates (same project/date already logged — API duplicate protection working, error shown in modal), diagnosable via the December listing. Manager Team tab renders others' logs | PASS (with seed-duplicate explanation) |
| /projects | Assigned-project cards (employee), all projects (manager) | Card link navigates to detail (/projects/1) with members/worklogs sections; manager New project modal creates "Phase Five Project" (card appears, detail opens at /projects/6); assign modal opens and confirm submits (see limitation below) | PASS (assign conclusiveness: partial) |
| /projects/:id | Detail with members, worklogs, actions | Renders for assigned employee and manager-created project; assign modal opens from detail | PASS |
| /users | Admin-only (direct URL as employee/supervisor redirects to /) | Admin: create user modal (role select = Employee) → user findable via search filter; reset-password modal → success feedback; delete flow → API confirms user gone (search returns empty). Manager read access was API-verified in Phase 4 | PASS |
| /roles | Admin-only (employee direct URL redirects to /) | Page renders role cards + permission matrix; create-role modal creates "P5 Role" (card appears) | PASS |
| Unknown route (*) | Redirects to / (code-verified; SPA catch-all) | — | PASS by code + redirect behaviour on protected routes |

Navigation/redirects: sidebar links per role (employee sees no admin section; supervisor/manager layouts verified by role journeys); direct-URL guard redirects confirmed for /users and /roles (employee + supervisor); unauthenticated deep link to /attendance → /login; logout via user menu (trigger + Sign out) returns to /login for admin and employee; unknown-path API behaviour was Phase 3 (JSON 404).

## 2. Component/form/UX verification

- Buttons/inputs/selects/modals/tables/search/filters/pagination/date+time inputs: exercised per page above (search filter on Users; month inputs on Attendance/WorkLogs/Leave balances; status filters are API-covered and render in lists; pagination controls render on long lists — Users page_size 15 matches its Pagination component; page navigation itself was API/Infrastructure-verified in Phase 3, and list paging rendered without errors here).
- Forms: valid submissions succeed with success toasts (leave, worklog, correction, project, user, role, adjustment, manual attendance); empty submissions are blocked by required validation (login) or server field errors (leave reason <10 chars shows the exact server message under the field); cancel paths close modals without saving (modal Cancel buttons clicked in flows; Escape also closes — below); reset behaviour = reopening forms shows defaults/preselection (worklog project preselect verified).
- Loading/empty/error/success states: "Loading dashboard…" observed; skeleton-less spinners on submit buttons (static + observed during saves); empty/error surfaces exist per list (EmptyState component; search with no match after user deletion rendered the empty state); success toasts observed for every mutation above.
- Keyboard: Tab from page body moves focus to a control (verified: focus lands on a link); Escape closes the change-password modal (verified); form fields are reachable in order. Focus is NOT moved into opened modals (document.activeElement stays BODY — FE-04 residual).
- Responsive: at the 744px viewport, dashboard shows no horizontal overflow (729 ≤ 744); CSS defines breakpoints at 1200/1024/820/640px plus prefers-reduced-motion, and the mobile sidebar/menu-button markup is present. True 375px/768px device emulation was not available in this browser harness (no resize/emulation tool exposed) — recorded as a limitation, not a pass claim for handset sizes.

## 3. Console and network

- Console (error level): the only recurring error was favicon.ico 404 on every navigation (FE-01, fixed — see §4). No React errors, no hydration/runtime exceptions, and no application console.* output were observed in any journey. The console tool accumulates messages across document loads in the same tab, so pre-fix favicon entries persist in its history; the fresh-document network capture after the fix shows zero failed requests (failed_final = []), and curl confirms /favicon.svg serves correctly with the link present in index.html.
- Network: expected client errors only (401/400 on the deliberate invalid-login and validation attempts, duplicate-worklog protection on seeded dates). No 500s, no failed assets (post-favicon-fix), no unexpected endpoints — every XHR matched the Phase 3 inventory and payload audit, with Authorization: Bearer attached by the axios interceptor (verified in Phase 3 live smoke with the same client shapes).
- A login-page screenshot was captured and visually inspected (centered card, demo buttons, readable type at 744px — clean layout, no overlap).

## 4. Defects found and fixed in Phase 5

### FE-01 — Missing favicon caused a 404 on every page load [Low] [FIXED]
- Location: frontend/index.html (no icon link), frontend/public/ (did not exist).
- Evidence: console/network showed GET /favicon.ico → 404 repeatedly (37+ occurrences across journeys).
- Fix: added frontend/public/favicon.svg (simple "A" tile) + <link rel="icon"> in index.html. Verified: fresh-document network has zero failed requests; production build passes (public asset copied to dist; Django serves it same-origin).

### FE-02 — API object-level errors rendered as raw Python reprs in the UI [Medium] [FIXED]
- Location: backend/apps/core/exceptions.py api_exception_handler — str(data["detail"]) on a one-element list of ErrorDetail produced "[ErrorDetail(string='Invalid username or password.', code='invalid')]", which the frontend faithfully displayed (reproduced in-browser on the login page, affecting every {"detail": ...} service error: quota, already-checked-in, overlap, etc.).
- Fix: unwrap single-element list/tuple detail values to their first element's string. Regression test added (apps.core.tests_phase3 test_object_level_detail_error_is_clean_string); core module green (21 tests), full suite 280/280 green after the fix.
- Verification: browser invalid-login now shows exactly "Invalid username or password." with no repr artefacts.

### FE-03 — Form controls had no programmatically associated labels [Low] [FIXED]
- Location: frontend/src/components/ui.jsx Field (label htmlFor rarely passed, inputs had no id — e.g. the month inputs had neither label nor aria-label: labels=0 in-browser).
- Fix: Field now generates a stable id via useId and clones its child with that id (preserving any explicit id/htmlFor), so every Field-wrapped control is label-associated; plus aria-label="Month" on the four bare month inputs (Attendance ×1, WorkLogs ×2, Leave balances ×1).
- Verification: change-password modal first input now reports labels=1 with an id; month input reports aria-label "Month" in-browser; production build passes. Design unchanged.

## 5. Residual observations (not fixed in Phase 5)

- FE-04 Modal focus management [Low]: opening a modal does not move focus into it and Tab is not trapped (activeElement remains BODY on open). Escape-close and Tab order work. A focus-trap/initial-focus improvement is recommended as its own small change (SA-22 family); not rushed into this phase to avoid destabilising modal behaviour.
- FE-05 Remaining bare toolbar controls rely on placeholders (search boxes) rather than labels; month inputs are now aria-labelled. Screen-reader naming for search/filter inputs is a tidy-up candidate.
- Project assign-member conclusiveness [Info]: the assign modal opened and the confirm action submitted without an error surface, but my automation could not deterministically set the member select (default selection behaviour), so member-addition was not isolated as conclusively as other flows. The underlying assign APIs are fully verified (Phases 2–4) and the modal path exercised without failure; a manual click-through is recommended in the next UI pass.
- Duplicate-submission rapid double-click in-browser was not executed as its own probe (buttons enter a disabled saving state — static-verified; server-side duplicate protections are test-verified in Phases 2–3).

## 6. Limitations of this phase (explicit)

- Single browser engine: only the in-app Chromium was available; Firefox/Safari/WebKit were not tested (no other browsers installed/reachable in this environment).
- No viewport-emulation tooling: responsive claims are limited to the 744px live viewport + CSS breakpoint audit (1200/1024/820/640) + overflow measurement, not true device emulation at 375px.
- Dev server (Vite) was used for browser journeys, not the production Django-served build; the production build compiles, but deep-link/asset behaviour of dist was verified at HTTP level in Phase 3, not visually in-browser.
- Data was the seeded demo set (plus a handful of rows created during journeys) on a throwaway database; edge-data rendering (huge lists, long names) is covered indirectly via pagination tests, not visually probed per page.

## 7. Result

All routes load and render without blank pages or runtime errors; every exercised interactive element, form, modal, filter, and navigation path performed its advertised function, with server validation messages surfacing correctly. Three frontend-facing defects were found and fixed (favicon 404 noise, ErrorDetail repr leakage, missing label associations), each re-verified in-browser and by the test suite (280 backend tests green, production build green). Test servers and the seeded temp database were shut down and deleted after the run; the unrelated app on port 5173 was never touched.
