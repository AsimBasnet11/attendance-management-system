# Attendly — PERFORMANCE AND RELIABILITY REPORT  (Phase 8)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System |
| Phase executed | Phase 8 — Performance and Reliability Testing (isolated staging only; no production load testing) |
| Date | 2026-12-21 |
| Environment | Local Windows staging: Django threaded runserver (--noreload, DEBUG=false, SQLite WAL temp DB seeded with seed_demo + 40 load users: 75 users, 1,511 attendance rows, 320 worklogs, 69 assignments) on 127.0.0.1:8000; equivalent stdlib load harness (Locust is not installed in this environment — persistent HTTP connections per virtual user, same measurement shape). Gunicorn cannot run on Windows (fcntl), so the local server is a single-process threaded dev server — numbers are indicative for this laptop-class staging, NOT a Render capacity proof (see §7). |
| Retest status | Full backend suite after fixes: 305 tests OK. Frontend production build green. |

## 1. Load test results (read mix, persistent connections, login once per VU)

Endpoints cycled per VU: dashboard summary, attendance records (month), worklogs (month), leave-balances/current, projects list. Durations 20s per level (25s at 35 users).

| Concurrent users | Requests | Errors | Error % | Throughput | Avg ms | Median ms | P95 ms | Max ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 2,355 | 0 | 0.0 | 117.6 req/s | 40.8 | 38.5 | 60.5 | 86.6 |
| 10 | 2,223 | 0 | 0.0 | 110.9 req/s | 83.5 | 79.5 | 119.0 | 268.0 |
| 20 | 2,038 | 0 | 0.0 | 101.5 req/s | 168.7 | 164.1 | 232.7 | 687.9 |
| 30 | 1,918 | 0 | 0.0 | 95.3 req/s | 254.6 | 247.5 | 362.3 | 1,032.1 |
| 35 | 2,427 | 0 | 0.0 | 96.6 req/s (25s) | 296.7 | 313.5 | 432.7 | 515.7 |

Baseline (5 users) per-endpoint averages: dashboard 54.4ms (p95 68.6), attendance 35.5 (50.5), worklogs 36.3 (50.9), leave-current 41.4 (55.5), projects 36.5 (49.4). At 35 users per-endpoint p95: dashboard 410.8ms, attendance 441.4, worklogs 384.9, leave-current 452.6, projects 335.1. Throughput saturates around ~95–118 req/s on this box (server + generator share one CPU, single-process server — treat as a floor for relative comparison, not an absolute ceiling). No timeouts (15s client timeout never hit) and zero errors at every level.

Login burst (separate measurement): 5 parallel logins p95 0.95s; 10 → 1.65s; 20 → 3.36s; 30 → 5.05s; 35 → 6.06s (max 6.73s). PBKDF2 verification is CPU-hard by design; simultaneous morning logins queue. This is the weakest point at 35-user scale (see Recommendations).

Write burst (35 distinct users in parallel, one stage at a time): check-in avg 477ms p95 836ms (35×200), break-in avg 452ms p95 825ms (35×200), break-out avg 478ms p95 861ms (35×200), check-out avg 459ms p95 811ms (35×200). SQLite single-writer queueing is visible (latency ≈ serialised writes) but no lock failures, no 503s, no lost writes — the retry-on-lock + WAL design held under a full-office simultaneous clock-in simulation.

## 2. Database performance

Query counts (CaptureQueriesContext, seeded scale; steady state):
- Attendance list (month, 50/page): 2 queries. Worklogs list: 2. Users list: 6. Corrections list: 6. Projects list (20/page): 17. Dashboard: 15 (employee) / 21 (admin, pre-fix count 13/19 +2 for the Phase 2 balance-usage attach) — the heaviest read endpoint, ~10 small COUNT/aggregate queries; each <0.1ms locally at this scale, but it is the first candidate if row counts grow 10×.
- Leave-balances list was the outlier: 153 queries steady (75 balances) — fixed in this phase (see §5): now 5 queries.

Indexes (EXPLAIN QUERY PLAN, SQLite): every hot path uses an index — attendance (user_id,date), worklogs (user_id,date), leave requests (user_id,status), balances unique (user,year,month), assignments (user_id,is_active). No missing-index findings at current scale. DB file 0.82MB at seed scale (75 users incl. 40 load users, 1,511 attendance, 320 worklogs); WAL mode on, busy_timeout 30s, synchronous NORMAL (via core apps.py pragmas — journal_mode reported 'wal').

Transaction behaviour: write services use atomic blocks + select_for_update + retry-on-lock (5 attempts); the 35-way parallel write burst produced zero lock errors. Postgres (production) replaces SQLite write serialisation with row locks — the same code paths were approval-race-tested in Phase 6 (single-winner semantics hold), but a Postgres staging load run is still recommended before drawing capacity conclusions (§7).

## 3. Reliability results

- Network interruption: a client loop hitting the dashboard every 0.3s ran 15/15 OK before a kill; the server process tree was killed mid-loop, restarted ~4s later; requests succeeded again with first success ≈2s after the restart command (window stats: before 15/15, downtime window 3/5 — the 3 successes are post-restart responses inside the window, after 15/15). No hung connections beyond the 5s client timeout, no server crash on restart, state intact (temp DB).
- Database down: a server instance pointed at a nonexistent SQLite directory fails fast at startup (connection refused for all probes — Django checks/migrations need the DB), i.e. it never serves half-broken pages. The health endpoint's 503 contract is covered by a new permanent test (mocked cursor failure → 503 {database: unavailable}); healthy → 200 {database: ok}. API error behaviour with DB down at runtime (500-class response, no traceback with DEBUG=false) follows from the exception envelope findings in Phase 3/7.
- Repeated submissions: duplicate check-in/worklog/leave/correction protections re-verified under load conditions in Phase 6 E2E-09 (exactly-one semantics) and in the write burst here (35/35 distinct-user writes 200, no duplicates possible by unique constraints).
- Timeouts: none observed (max latency 1.03s at 30-user read load; login queue max 6.73s at 35 parallel — bounded by PBKDF2 CPU, not hangs).

## 4. Frontend performance

- Bundle (production build, gzip sizes): BEFORE lazy routes — single JS 372,031 B (111,299 B gz), CSS 42,062 B (8,331 B gz). AFTER route-level code-splitting (pages lazy, Login + shell eager) — main JS 274,325 B (92,401 B gz, −17% initial JS), per-route chunks 0.17–4.8 KB gz loaded on demand (Dashboard 2.85 KB gz, Attendance 4.80, Leave 4.67, WorkLogs 3.41, Users 3.59, Corrections 3.14, ProjectDetail 3.17, Roles 2.59, Projects 2.03 + small shared/icon chunks); CSS unchanged. Total dist assets 420,594 B raw / 134,300 B gz.
- Note: Django's SPA file serving sends dist assets uncompressed (FileResponse; transferSize on localhost ≈ raw size). Serving pre-compressed .gz siblings or proxy-level gzip would cut the main JS transfer from ~274 KB to ~92 KB on real networks — recommended (§6), not implemented here (build-plugin change).
- Browser timing (production build served by Django on :8000, localhost): login page navigation responseEnd 109ms, DOMContentLoaded 219ms, load 220ms (main JS request 29ms local); dashboard reload (warm cache) DCL 33ms with Dashboard/useList/icon chunks fetched from the lazy split. LCP entries were not exposed by the harness's PerformanceObserver capture — not claimed. Dev-server (Vite) timings from Phase 5 are not used as production evidence.
- Large tables: lists are server-paginated (max page_size 200 enforced; UI requests ≤200 rows, mostly 12–50) — no unbounded rendering found. Re-render review: Auth/Toast contexts are memoised; no confirmed unnecessary-render defect (no React Profiler instrumentation in the app — stated as static review only).

## 5. Fixes applied in Phase 8 (with retest)

1. PERF-01 Leave-balances N+1 (was SA-15): 153 → 5 queries steady-state. Fix: viewset prefetches each user's approved leave requests (to_attr cache) and services.month_usage computes from the cache; the per-list ensure-balance sweep (75 individual get_or_create calls) became one bulk INSERT (ensure_balances_for_month, ignore_conflicts). Regression test: apps.leaves.tests_phase8 (query count <25 for 8 users + derived values intact). Leaves module: 39 tests OK.
2. PERF-02 Single-bundle frontend: route-level React.lazy for the nine authenticated pages + Suspense fallback in Layout. Initial JS −17% gz; verified by build chunk listing, browser resource timeline (Dashboard chunk only after login), and the Phase 6-style login/dashboard smoke on the prod build.
3. Reliability test added: apps.core.tests_phase8 health-probe 503/200 contract.
Full suite after fixes: 305 tests OK. No behaviour changes beyond performance (values, statuses, and sweep semantics preserved — Phase 3 sweep test still green).

## 6. Bottlenecks and recommendations

1. Login CPU (PBKDF2) under simultaneous morning logins — p95 ~6s at 35 concurrent on this box. Mitigations in order: accept staggered arrivals (typical), more CPU/workers on the Render plan, keep access-token lifetimes so re-auth is rare. Do not weaken the hasher iterations to chase speed.
2. Dashboard query count (21 admin) — consolidate the ~10 COUNT/aggregate queries into fewer conditional aggregates if attendance rows grow into the hundreds of thousands; currently each is sub-millisecond at seed scale.
3. Serve dist assets compressed (precompressed .gz + Accept-Encoding negotiation in serve_frontend, or confirm Render edge compression) — largest single transfer win available (~180 KB saved on first load).
4. Re-run load on Postgres staging with the real Gunicorn topology (2 workers × 4 threads) before making capacity claims for Render; SQLite-local numbers are a floor, and the generator sharing the host CPU deflates throughput.
5. Render plan check (cannot be measured from here): confirm actual CPU/RAM of the current plan in the Render dashboard, upgrade the free PostgreSQL before its 30-day expiry (render.yaml's own warning), and watch login-latency + DB CPU metrics at next month-start peak.

## 7. Method limitations (explicit)

- No Locust (not installed; a persistent-connection stdlib harness was used instead — same measurement shape, results not cross-calibrated with Locust).
- Generator and server shared one Windows laptop CPU; Gunicorn unavailable on Windows (fcntl) — local server was Django's threaded runserver, not the Render Gunicorn topology.
- SQLite only (production is Postgres); durations were 20–25s per level (steady-state indication, not soak/endurance); OS CPU/memory sampling of the server process was not captured (resource-utilisation columns therefore report config/process shape, not measured utilisation).
- Frontend timings are localhost/LAN-free numbers for relative comparison; real-network timings will be dominated by the transfer sizes in §4.
