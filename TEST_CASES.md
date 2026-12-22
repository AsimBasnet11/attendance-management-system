# Attendly — TEST_CASES  (Phase 0 catalogue; execution in later phases)

How to read: Type P=positive N=negative B=boundary E=edge. Priority P0=critical-path (must run first), P1=important, P2=nice-to-have. Level: U=unit, I=integration/API, B=browser/manual, M=multi-user, D=database assertion, C=concurrency, PR=production read-only. "Existing" = covered by the current 76-test Django suite (see TEST_EXECUTION_REPORT.md); "New" = catalogue-only until execution phase. Accounts per TEST_PLAN §6. Unless stated, server timezone Asia/Kathmandu, fresh isolated test DB, tokens via real login (not force_authenticate) for AUTH group.

## TC-AUTH — Authentication & sessions (Critical)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-AUTH-01 | Login valid username+password returns access+refresh+user (role, permissions) | P | P0 | I | 200, tokens present, user payload complete | Yes |
| TC-AUTH-02 | Login by email (mixed case) works | P | P0 | I | 200 same as username login | Yes |
| TC-AUTH-03 | Wrong password | N | P0 | I | 400 {detail: Invalid username or password}, no tokens | Yes |
| TC-AUTH-04 | Unknown username / unknown email | N | P0 | I | 400 generic message (no user enumeration) | Partial |
| TC-AUTH-05 | Inactive user login attempt | N | P0 | I | Rejected (observe exact message; authenticate() hides it — F-11) | New |
| TC-AUTH-06 | Empty/missing username or password fields | N | P1 | I | 400 field errors in envelope | New |
| TC-AUTH-07 | GET /auth/me/ with valid token; with no token; with garbage token | P/N | P0 | I | 200 profile / 401 / 401 | Yes |
| TC-AUTH-08 | PATCH /auth/me/ allowed fields (first/last/phone/email) persists, email lower-cased | P | P1 | I | 200 updated; email unique conflict → 400 | New |
| TC-AUTH-09 | PATCH /auth/me/ with role/is_active/is_superuser injection attempt | N | P0 | I | Ignored/blocked (allow-list in view) — privilege unchanged | New |
| TC-AUTH-10 | Refresh happy path: expired access + valid refresh → new pair, old refresh blacklisted | P | P0 | I | 200 new tokens; replay of old refresh → 401 | New |
| TC-AUTH-11 | Refresh with blacklisted/expired/garbage/missing token | N | P0 | I | 401/400, no new tokens | New |
| TC-AUTH-12 | Logout blacklists refresh; reuse after logout → 401 on refresh; logout without refresh → 400; logout with invalid refresh → 200 (observed behaviour) | P/N | P0 | I | As stated; confirm invalid-token 200 is accepted policy | New |
| TC-AUTH-13 | Access token expiry (short JWT_ACCESS_MINUTES in test env): API falls to refresh once, UI interceptor single-flight under parallel 401s | E | P1 | I+B | One refresh call, queued requests succeed, no redirect loop | New |
| TC-AUTH-14 | Change password: correct current → 200 and new password logs in, old fails | P | P0 | I | As stated | Yes |
| TC-AUTH-15 | Change password: wrong current; mismatched/short/common/numeric/similar new password | N | P1 | I | 400 each, password unchanged | Yes (wrong current) / New (validators) |
| TC-AUTH-16 | After own password change, pre-existing refresh token from second session still works? | E | P1 | I | Document actual behaviour (expected: still valid — F-08) | New |
| TC-AUTH-17 | Deactivated user with still-valid access token calls /me/ and a business endpoint | N | P0 | I | 401 (inactive → no permissions) | New |
| TC-AUTH-18 | Repeated failed logins (spray-lite, 20 attempts) — observe throttling/lockout absence | E | P2 | I | Record behaviour; no lockout expected (F-11) | New |

## TC-USR — User management (High)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-USR-01 | Admin creates user (all fields) → 201, employee_code auto-assigned EMP#### when blank | P | P0 | I | As stated, role applied | Yes |
| TC-USR-02 | Create with duplicate username (case variant), duplicate email (case variant), duplicate employee_code | N | P0 | I | 400 field errors | Yes (email) / Partial |
| TC-USR-03 | Create without password; with weak password (short/common/numeric) | N | P1 | I | 400 | New |
| TC-USR-04 | Employee/Supervisor/Manager attempt POST /users/ | N | P0 | M+I | 403 (manager read-only) | Yes |
| TC-USR-05 | Project Manager lists users (view_user) but cannot create/edit/delete | N/P | P1 | M+I | 200 list / 403 writes | Yes |
| TC-USR-06 | Supervisor: GET /users/ denied (no view_user beyond baseline) | N | P0 | M+I | 403 | Yes |
| TC-USR-07 | Admin updates role/department/designation/phone; role=null allowed | P | P1 | I | 200 persisted | Partial |
| TC-USR-08 | Self-protection: admin cannot delete self, deactivate self, or change own role | N | P0 | I | 400 each | New |
| TC-USR-09 | Delete user with history → cascades attendance/leave/worklogs (assert in DB) | E | P1 | D | Rows gone per CASCADE; projects survive with SET_NULL managers | New |
| TC-USR-10 | Admin set-password via POST /users/{id}/set-password/ works; weak password rejected | P/N | P1 | I | 200 / 400 | New |
| TC-USR-11 | Custom role with accounts.change_user ONLY attempts set-password on a superuser | N | P0 | M+I | Probe: expected currently ALLOWED = escalation finding (F-12) | New |
| TC-USR-12 | Non-admin with change_user edits another user profile fields | N | P1 | M+I | Probe actual gate (change_user suffices) | New |
| TC-USR-13 | User list search (?search=), filter role/is_active/department, ordering, pagination bounds | P | P2 | I | Correct subsets; page_size>200 capped at 200 | Partial (query-count test exists) |
| TC-USR-14 | Concurrent creates racing for next employee_code | E | P2 | C | No 500; either unique codes or clean 400 (probe race) | New |

## TC-ROLE — Roles & permissions (Critical)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-ROLE-01 | GET /auth/me/ permissions union: baseline + role + direct + group; superuser = all; inactive = none | P | P0 | U/I | Exact sets per account type in §6 matrix | Yes (baseline) / Partial |
| TC-ROLE-02 | Endpoint×role matrix: every write endpoint attempted as Employee, Supervisor, Manager, Admin, No-Role, Inactive | N | P0 | M+I | 403 for all non-holders even when UI hides the action (direct API) | Partial (spot checks exist) |
| TC-ROLE-03 | Baseline probe: Supervisor can file own leave + view own balances, view assigned projects, own worklogs (contradicts README matrix) | E | P0 | M+I | Observe actual (expected allowed — Q-03/F-04) | Partial (projects) |
| TC-ROLE-04 | Manager baseline probe: own attendance + own correction submit allowed | E | P1 | M+I | Allowed per baseline | Yes |
| TC-ROLE-05 | No-Role active user: self-service works (attendance own, leave own, worklog on assigned project) | E | P1 | I | Baseline only | New |
| TC-ROLE-06 | Create custom role, grant selected perms via permission_ids, assign to user, verify immediate effect without re-login semantics (has_perm resolves fresh; /me/ reflects) | P | P1 | I | Effective on existing tokens for perm checks | New |
| TC-ROLE-07 | Edit Administrator system role removing a permission — non-superuser Administrator-role user loses it until next migrate/sync_roles | E | P1 | M+I | Observe + document (F-13) | New |
| TC-ROLE-08 | Delete system role → 400; delete custom role in use → 400 (PROTECT); delete unused custom role → 204 | N/P | P1 | I | As stated | New |
| TC-ROLE-09 | Role list requires view_role/manage_roles; Employee/Supervisor read attempts | N | P1 | M+I | 403 | Yes |
| TC-ROLE-10 | GET /permissions/ grouped shape {results:[{app,label,permissions[]}]}; Employee denied | P/N | P2 | I | As stated | New |
| TC-ROLE-11 | sync_roles resets system roles to code defaults, leaves custom roles untouched; Administrator regets all | P | P2 | I+D | As stated (run on copy) | New |
| TC-ROLE-12 | Frontend gating divergence: disallowed route typed directly (e.g. Employee→/roles, Supervisor→/users) redirects to /; sidebar items absent per can() | N | P1 | B | Redirect, no data call succeeds (API is the guard) | New |

## TC-ATT — Clock in/out (Critical)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-ATT-01 | Check-in fresh day → record today, status present, source auto, check_in≈now (Kathmandu) | P | P0 | I | As stated | Yes (dup-cover) |
| TC-ATT-02 | Double check-in same day | N | P0 | I | 400 already checked in | Yes |
| TC-ATT-03 | Check-out happy path after check-in → work minutes computed | P | P0 | I | As stated | Yes (via break-close) |
| TC-ATT-04 | Check-out without check-in; double check-out | N | P0 | I | 400 each | Partial |
| TC-ATT-05 | Check-out closes open break; break minutes kept in total | P | P0 | I | break_out set = checkout time, totals consistent | Yes |
| TC-ATT-06 | Check-in on approved-leave day | N | P0 | M+I | 400 on approved leave | New |
| TC-ATT-07 | GET records/today/ shape {date, server_time, record|null} before/after check-in | P | P1 | I | As stated | New |
| TC-ATT-08 | Employee list scoped to self even with ?user=other; Supervisor/Admin see all | N/P | P0 | M+I | No cross-user leak | Yes |
| TC-ATT-09 | Manual create/patch/delete: Employee/Supervisor/Manager denied; Admin (manage_attendance) allowed for any user | P/N | P0 | M+I | 403 vs 201/200; duplicate (user,date) → 400 | Yes |
| TC-ATT-10 | Manual create future date → 400; create check_out<check_in → 400; break_out<break_in → 400; break without check-in → 400 | N | P1 | I | Field errors | Partial |
| TC-ATT-11 | Manual edit changing owner user_id → 400 | N | P1 | I | Rejected | New |
| TC-ATT-12 | Manual edit shortening an already-recorded break pair: total_break_minutes must NOT stay inflated | E | P0 | I+D | Probe suspected monotonic-max defect (F-06) | New |
| TC-ATT-13 | Manual create with status=on_leave (no leave request) → record persists un-recalculated | E | P2 | I | Observe; note segregation from Leave flow | New |
| TC-ATT-14 | Month register filters: ?month=YYYY-MM, ?date_from/date_to combos, ordering, search by name/code | P | P1 | I | Correct subsets | Partial |
| TC-ATT-15 | No-record day = implicitly absent (no row created by any job — none exists) | E | P2 | I+D | Register simply lacks the user that day | New |
| TC-ATT-16 | Inactive user clock actions with fresh login impossible; with prior token → 401 | N | P1 | M+I | As stated | New |
| TC-ATT-17 | Parallel duplicate check-ins (10 simultaneous) on isolated DB | E | P0 | C | Exactly one record; losers 400/503-clean, no 500, no duplicates | New |
| TC-ATT-18 | Business-day boundary: check-in at 23:59 KTM vs 00:01 KTM lands on respective dates (mock today) | B/E | P1 | U | Correct date attribution | New |

## TC-BRK — Breaks (Critical; one pair/day per code — Q-02)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-BRK-01 | break-in after check-in → break_in set, is_on_break | P | P0 | I | As stated | Partial |
| TC-BRK-02 | break-in before check-in; after check-out | N | P0 | I | 400 each | Yes (no check-in) |
| TC-BRK-03 | Second break-in while break open | N | P0 | I | 400 break already in progress | New |
| TC-BRK-04 | break-out happy path adds pair minutes to total_break_minutes exactly once | P | P0 | I+D | Totals consistent after save/recalc (no double count) | Yes (calc) |
| TC-BRK-05 | break-out without break-in; double break-out | N | P1 | I | 400 each | New |
| TC-BRK-06 | Second break after completed break same day | N | P0 | I | 400 already taken your break (Q-02) | Yes |
| TC-BRK-07 | Break spanning check-out (auto-close) incl. break longer than remaining span edge: break_in 16:00, check-out 17:00, check-in 09:00 | E | P1 | U/I | Work = span − break, floored at 0 | Partial |
| TC-BRK-08 | Zero-length break (in==out) and 1-minute break rounding (minutes_between floors seconds) | B | P2 | U | 0 / 1 minute per floor semantics | New |

## TC-CALC — Status & minutes calculation (Critical; thresholds per Q-01 default 420/240)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-CALC-01 | Work exactly 420m (no break) → present | B | P0 | U | present | Yes (via 480-span minus breaks style cases) |
| TC-CALC-02 | Work 419m → half_day; 240m → half_day; 239m → absent | B | P0 | U | Boundary-correct | Yes (half/short cases) |
| TC-CALC-03 | Span minus break: 480m span − 60m break = 420 → present | P | P0 | U | present, break=60 | Yes |
| TC-CALC-04 | Manual break pair subtracted even when stored total is 0/lower (max semantics) | P | P1 | U | Pair minutes win when larger | Yes |
| TC-CALC-05 | Stored legacy total_break_minutes larger than pair → total preserved (max) | E | P1 | U | Legacy preserved (document F-06 interplay) | New |
| TC-CALC-06 | Check-in only (no out) → present with 0 work minutes | E | P0 | U | As implemented (Q-11) | Yes |
| TC-CALC-07 | No check-in, status absent stays absent; holiday preserved when no check-in | E | P2 | U | As stated | Partial |
| TC-CALC-08 | on_leave record never recalculated even if times later present | E | P1 | U/I | Status stays on_leave | Yes |
| TC-CALC-09 | Break ≥ span → work floors at 0, status absent (or present if checked-in-only branch bypassed — pin actual) | B | P1 | U | No negative minutes | New |
| TC-CALC-10 | Seconds flooring: 7h59m59s span counts 479m | B | P2 | U | Floor semantics | New |
| TC-CALC-11 | total_work_hours/total_break_hours rounding (2dp) in serializer | P | P2 | I | Matches minutes/60 rounded | New |
| TC-CALC-12 | Thresholds follow env override (set WORK=480 in test env copy) — proves settings drive status, hardening Q-01 answer | E | P1 | U | Statuses shift accordingly | New |

## TC-CORR — Missed-attendance corrections (High)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-CORR-01 | Employee submits past-date correction (in+out, reason ≥10) → pending, own list shows it | P | P0 | M+I | 201 pending | Yes |
| TC-CORR-02 | Submit with neither time; reason <10 chars; future date; out<in | N | P0 | I | 400 each | Partial |
| TC-CORR-03 | Second pending for same user+date → 400 (serializer + DB partial-unique) | N | P0 | I | Rejected | Yes |
| TC-CORR-04 | After rejection, new pending for same date allowed; after approval, new pending allowed | E | P1 | I | Allowed (only pending blocks) | New |
| TC-CORR-05 | Supervisor approves → Attendance created/updated source=correction, totals/status recomputed, correction.attendance linked, reviewed_by/at/note set | P | P0 | M+I+D | As stated | Yes |
| TC-CORR-06 | Supervisor rejects → no Attendance change; status/note recorded | P | P0 | M+I | As stated | Yes |
| TC-CORR-07 | Employee/Manager approve or reject → 403; Admin approves → 200 | N/P | P0 | M+I | As stated | Yes (employee) |
| TC-CORR-08 | Double-approve; approve-after-reject; reject-after-approve | N | P0 | I | 400 only-pending | Yes (double approve) |
| TC-CORR-09 | Employee cancels own pending (DELETE → 204, row gone); cancel approved/rejected → 400; cancel others → 400/404 per scoping | P/N | P1 | M+I | As stated | New |
| TC-CORR-10 | Visibility: employee sees own only (even ?user=other); reviewer sees all; ?mine=true narrows | N | P0 | M+I | No leak | Yes |
| TC-CORR-11 | summary counts match list statuses for employee (own) vs supervisor (all) | P | P2 | I | pending/approved/rejected/total correct | New |
| TC-CORR-12 | Correction with no existing attendance and no requested check-in → approval 400 | N | P1 | I | Specific validation error | New |
| TC-CORR-13 | Correction on approved-leave date approved → attendance flips source/status, leave balance unchanged (Q-10) | E | P1 | M+I+D | Observe + document | New |
| TC-CORR-14 | Correction supplying only check-out onto existing check-in day recomputes span | P | P1 | I | Totals updated | New |
| TC-CORR-15 | Parallel approvals of same correction (supervisor+admin race) | E | P1 | C | Exactly one wins; other 400 | New |

## TC-LEAVE — Leave requests (Critical)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-LEAVE-01 | Employee requests full-day (1 day, reason ok) → pending; days=1 | P | P0 | M+I | As stated | Partial |
| TC-LEAVE-02 | Half-day requires same start=end AND period first/second; days=0.5 | P/N | P0 | I | 201 / 400s | Yes |
| TC-LEAVE-03 | Extra (additional/long) multi-day request → pending, days=inclusive span, quota untouched | P | P0 | I | As stated | Yes |
| TC-LEAVE-04 | Span >90 days → 400; end<start → 400; reason <10 → 400 | N | P0 | I | Field errors | New |
| TC-LEAVE-05 | Overlap vs pending and vs approved (touching endpoints count) → 400; adjacent non-overlap OK; rejected/cancelled do not block | B/E | P0 | I | As stated | Yes (overlap) |
| TC-LEAVE-06 | Quota at request: second full-day in same month while first approved → 400 with remaining count; first pending does NOT consume quota | B | P0 | M+I | As stated | Yes |
| TC-LEAVE-07 | Quota race: two pendings for last unit; approve first OK, approve second → 400 approval-time recheck | E | P0 | M+I+D | Exactly one approved; balance never negative | Partial (sequential recheck tested) |
| TC-LEAVE-08 | Approve full/half/extra by Admin (approve_leave) → status approved, reviewed fields, on_leave Attendance for EACH calendar day (incl. weekends — Q-05), half-day writes full-day on_leave (Q-06) | P | P0 | M+I+D | As stated | Yes (full) |
| TC-LEAVE-09 | Reject by Admin → no Attendance written, quota untouched | P | P1 | M+I | As stated | New |
| TC-LEAVE-10 | Supervisor approve/reject → 403 (no approve_leave); Employee approve own → 403 | N | P0 | M+I | Denied | Yes |
| TC-LEAVE-11 | Double-approve; approve-after-reject; reject-after-approve | N | P0 | I | 400 only-pending | Yes (double) |
| TC-LEAVE-12 | Cancel (DELETE) own pending → cancelled (row retained, 204); cancel approved → 400; edit approved → 400; edit others → 400 | P/N | P0 | M+I | As stated | Yes (approved cancel) |
| TC-LEAVE-13 | Employee edits own pending (dates/type/reason) revalidates overlap+quota; half-day period cleared for non-half types | P/N | P1 | M+I | As stated | New |
| TC-LEAVE-14 | Visibility scoping: employee own only; view_all (Admin) sees all; ?mine=true; Supervisor sees OWN only (baseline) — assert per Q-03 | N | P0 | M+I | No leak to other users data | Yes |
| TC-LEAVE-15 | On-behalf creation: Admin with user_id creates for employee (API); Employee passing user_id silently creates for self; target nonexistent → 400 | E | P0 | M+I | As implemented (Q-07) | Yes (admin-for) |
| TC-LEAVE-16 | Approval overwrites pre-existing attendance that day (times retained + status on_leave + note replaced) — pin actual DB state | E | P1 | D | Document (F-07) | New |
| TC-LEAVE-17 | Cross-month full-day 2026-01-31→2026-02-01 consumes 1 from Jan and 1 from Feb (needs balances) | B | P0 | U/I | Per-month split correct | New |
| TC-LEAVE-18 | Feb leap year (2028-02-28→03-01) and Dec→Jan year rollover counts | B | P2 | U | Calendar-correct | New |

## TC-LVBAL — Leave balances (Critical)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-LVBAL-01 | First touch creates (user,month) balance 1 full + 1 half from settings; unique per user-month | P | P0 | I+D | As stated | Yes |
| TC-LVBAL-02 | GET leave-balances/current/ returns current KTM month, auto-created | P | P1 | I | As stated | Yes |
| TC-LVBAL-03 | Derived usage: approve full+half+extra → full_used=1, half_used=1, extra excluded; available = entitlement+adj−used | P | P0 | I+D | As stated | Yes |
| TC-LVBAL-04 | Rejected/cancelled/pending never count in usage | N | P0 | I | Excluded | Partial |
| TC-LVBAL-05 | Cross-month approved span splits usage by overlap days per month | B | P0 | U/I | Jan/Feb each charged their days | New |
| TC-LVBAL-06 | Admin adjustment (+2 full, −1 half) via PATCH (manage_leave_balance) shifts availability; negative adjustment below usage → availability negative shown, approval still blocked | P/B | P0 | M+I | As stated | Yes (adjust) |
| TC-LVBAL-07 | Employee patch own balance → 403; Supervisor patch → 403; Admin patch nonexistent → 404 | N | P1 | M+I | As stated | New |
| TC-LVBAL-08 | List year+month as view_all user pre-creates balances for ALL active users; invalid month=13 → 400 for privileged caller; probe non-privileged invalid month handling | E | P1 | I | As stated / observe divergence | New |
| TC-LVBAL-09 | Inactive users excluded from pre-creation sweep; their existing balances unchanged | E | P2 | I | As stated | New |
| TC-LVBAL-10 | Balance never goes negative through approval path (quota recheck) even under parallel approvals (with TC-LEAVE-07) | B | P0 | C+D | available ≥ 0 always | New |

## TC-PROJ — Projects (High)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-PROJ-01 | Manager/Admin creates project (code upper-cased, created_by set); duplicate code (case-insensitive) → 400 | P/N | P0 | M+I | As stated | Yes (create) |
| TC-PROJ-02 | Employee creates → 403; Supervisor creates → 403 | N | P0 | M+I | Denied | Yes (employee) |
| TC-PROJ-03 | end<start → 400; manager_id inactive/nonexistent → 400; valid manager assigned | N/P | P1 | I | As stated | Yes (dates) |
| TC-PROJ-04 | Visibility: employee+supervisor see ONLY actively-assigned projects (distinct); manager/admin see all; search/filter status/manager | N/P | P0 | M+I | No leak of unassigned projects | Yes |
| TC-PROJ-05 | Update status active→on_hold→completed→active by manager; employee update → 403 | P/N | P1 | M+I | As stated | New |
| TC-PROJ-06 | Delete project without worklogs → 204 (+assignments cascade); with worklogs → 400 archive message | P/N | P0 | I+D | As stated | Yes (blocked) |
| TC-PROJ-07 | Member_count/assignments payload counts only active assignments | P | P2 | I | Correct after unassign/reassign | New |
| TC-PROJ-08 | List ordering/search/pagination query-count bounded (prefetch) | P | P2 | I | No N+1 blow-up claim (CaptureQueries) | Yes |

## TC-ASGN — Assignments (High)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-ASGN-01 | Manager assigns active user (201, project_role default Member, assigned_by set); employee assign → 403 | P/N | P0 | M+I | As stated | Yes |
| TC-ASGN-02 | Assign inactive/nonexistent user → 400 | N | P1 | I | Rejected | New |
| TC-ASGN-03 | Re-assign already-active user → 200 idempotent-ish, role updated, single row | E | P1 | I+D | No duplicate (UNIQUE) | New |
| TC-ASGN-04 | Unassign → is_active false + unassigned_on set; row retained; project disappears from employee list; unassign non-member → 400 | P/N | P0 | M+I+D | As stated | Yes |
| TC-ASGN-05 | Re-assign after unassign reactivates SAME row (assigned_on original preserved — pin actual) | E | P1 | D | History semantics documented | New |
| TC-ASGN-06 | available-users excludes active assignees, includes previously-unassigned; denied scopes per Q-09 probe | P/E | P1 | M+I | As stated / observe 404 edge | New |
| TC-ASGN-07 | assignments list (active only) vs serializer embedded assignments consistency | P | P2 | I | Match | New |
| TC-ASGN-08 | Supervisor (baseline view_project, no view_all) sees assigned project detail + members | E | P1 | M+I | Per Q-03 actuals | Partial |

## TC-LOG — Work logs (High)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-LOG-01 | Assigned employee creates log (today/past, desc ≥10, hours>0) → 201 | P | P0 | M+I | As stated | Yes |
| TC-LOG-02 | Unassigned employee on project → 400 not assigned; project manager of that project exempt; manage_worklogs holder exempt | P/N | P0 | M+I | As stated | Yes |
| TC-LOG-03 | Future date → 400; completed project → 400; on_hold project → allowed (pin actual) | N/E | P0 | I | As stated | Yes (future/completed) |
| TC-LOG-04 | Duplicate (user,project,date) → 400 edit-instead message | N | P0 | I | Rejected | Yes |
| TC-LOG-05 | Hours: 0/negative → 400; 24.01 single entry → 400; two projects 16h+9h same day → 400 exceeds 24 with already-count in message; exactly 24 total OK | B | P0 | I | As stated | Yes |
| TC-LOG-06 | Description <10 chars / blank → 400; hours quantised to 2dp (1.005→1.00/1.01 pin actual Decimal quantize) | N/B | P1 | I | As stated | New |
| TC-LOG-07 | Visibility: employee own only; manager/admin all (view_all_worklogs); filters ?user/project/month/date range | N/P | P0 | M+I | No leak | Yes |
| TC-LOG-08 | Edit own log OK; edit others → 403 unless manage_worklogs; owner-change attempt → 400; delete own OK; delete others → 403 (manager 204) | P/N | P0 | M+I | As stated | Yes |
| TC-LOG-09 | Edit into duplicate/total-over-24/future/completed states revalidated | N | P1 | I | 400 each | New |
| TC-LOG-10 | Log for project after unassignment (existing log editable?) → probe assignment check on update path | E | P1 | M+I | Document actual | New |
| TC-LOG-11 | Manager creates log FOR employee via user_id (manage_worklogs); employee passing others user_id creates for self | E | P1 | M+I | As implemented | New |
| TC-LOG-12 | Invalid month/date filters → 400 (with TC-XCUT-02) | N | P1 | I | 400 field errors | Yes |

## TC-DASH — Dashboard (Medium)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-DASH-01 | Payload shape per role: sections present only with matching permission (team stats only view_all_attendance, pending_leaves only view_all_leave, projects counts scoped, user_stats only view_user) | P | P1 | M+I | Omitted vs present correctly | New |
| TC-DASH-02 | my_month aggregates (minutes, breaks, present_days incl. half_day, record count) reconcile with records list for seeded month | P | P1 | I+D | Exact reconciliation | New |
| TC-DASH-03 | my_leave_balance vs GET leave-balances/current/ after approved full+half — MUST match | E | P0 | I | Probe suspected defect: dashboard uses unattached usage=0 (F-01) | New |
| TC-DASH-04 | my_week_worklog_hours Mon→today range; team variant only with view_all_worklogs | B | P2 | I | As stated | New |
| TC-DASH-05 | No balance row yet → my_leave_balance null (not zeros) | E | P2 | I | null | New |
| TC-DASH-06 | Unauthenticated dashboard → 401 | N | P1 | I | Denied | New |

## TC-XCUT — Cross-cutting API (High/Medium)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-XCUT-01 | Error envelope: every 4xx returns {detail, errors|null} with first-field message; field errors surface under errors{field:[msg]} | P | P1 | I | Consistent shape spot-checked per module | Partial |
| TC-XCUT-02 | Invalid date (?date_from=2026-13-40, garbage) and month (?month=2026-13 / abc) → 400 on records/corrections/leaves/worklogs | N | P0 | I | 400 field-tagged, never 500/empty-200 | Yes (several) |
| TC-XCUT-03 | Unauthenticated GET/POST on each resource → 401; wrong-method (DELETE corrections collection etc.) → 405 | N | P1 | I | As stated | Partial |
| TC-XCUT-04 | Pagination: default 20, ?page=2 disjoint, page_size=200 cap, page_size=0/negative/garbage behaviour pinned | B | P1 | I | As stated | New |
| TC-XCUT-05 | Search + ordering + filterset combos return correct subsets (records/worklogs/leaves/projects/users) | P | P2 | I | As stated | Partial |
| TC-XCUT-06 | Nonexistent ids → 404 envelope on detail/update/delete across modules; malformed JSON body → 400 | N | P1 | I | As stated | New |
| TC-XCUT-07 | Trailing-slash and SPA fallback: /api/* unknowns 404 JSON; /attendance, /projects/5 deep links serve index in prod build; /api/health/ 200 {database:ok} | E | P1 | I (E2/prod build) | As stated (config.urls guards) | New |
| TC-XCUT-08 | Timezone: record created 2026-…T09:58+05:45 stored/returned as same instant; browser in UTC still displays converted local time (expected UI behaviour — confirm no hidden +05:30 shift) | E | P0 | I+B | No 15-min drift feud (KTM vs Kolkata regression) | New |
| TC-XCUT-09 | SQLite-lock resilience: sustained parallel writes on isolated copy → successes or clean 503 {detail: server busy}, zero 500s, retry decorator exercised | E | P1 | C | As stated | New |
| TC-XCUT-10 | Oversized/edge payloads: 100k-char reason, unicode names, negative page_size, hours="abc" → clean 400s | N | P2 | I | No 500s | New |
| TC-XCUT-11 | GET /api/health/ with DB down (simulated in E3 by bad DATABASE_URL in a subprocess) → 503 database unavailable | E | P2 | I | As stated | New |

## TC-UI — Browser flows (Medium/Low; manual until harness exists)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-UI-01 | Login page: valid/invalid flows, error toast/message, redirect to /, token persistence across reload | P/N | P0 | B | As stated | New |
| TC-UI-02 | Clock panel state machine: buttons appear per record state (Check in → Start/End break → Check out; disabled while pending), double-click races | P/E | P0 | B+M | UI mirrors TC-ATT server truths | New |
| TC-UI-03 | Attendance page: my-month stats, team tab only with view_all, manual add/edit modal only with manage_attendance (Admin), correction shortcut modal submits with isoFromLocal times | P | P1 | B | As stated | New |
| TC-UI-04 | Corrections page: submit form validation mirrors API (reason, times), reviewer approve/reject with note, summary cards | P | P1 | B+M | As stated | New |
| TC-UI-05 | Leave page: balances current month, request form half-day auto end-date, extra-leave notice text, admin approvals + balance-adjustment modal (signed numbers), cancel flow | P | P1 | B+M | As stated | New |
| TC-UI-06 | Projects + detail: create/edit modal (ProjectModal), member assign/unassign with available-users, delete guard message surfacing | P | P1 | B+M | As stated | New |
| TC-UI-07 | WorkLogs page: create/edit/delete own, team view for managers, month picker, 24h error surfacing | P | P1 | B+M | As stated | New |
| TC-UI-08 | Users page: create/edit/set-password/delete (self-row protections), search/filter; Roles page: matrix toggle save, system-role delete blocked message | P/N | P1 | B | As stated | New |
| TC-UI-09 | Session expiry UX: force-expire access (wait or short env), action → silent refresh → success; kill refresh → redirect /login, no loop | E | P1 | B | As stated | New |
| TC-UI-10 | Layout: sidebar grouping (Workspace/Administration), change-password modal incl. mismatch 8-char hint, mobile menu, logout from user menu | P | P2 | B | As stated | New |
| TC-UI-11 | Empty/loading/error states per list page with API stopped (Network Error message) and with 403 | E | P2 | B | Friendly messages, no blank crash | New |

## TC-CONC — Concurrency & integrity (Critical)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-CONC-01 | Parallel leave approvals racing last quota unit (see TC-LEAVE-07) on SQLite copy AND Postgres docker | E | P0 | C+D | One winner, balance ≥0, no dup on_leave rows | New |
| TC-CONC-02 | Parallel correction approvals (TC-CORR-15) | E | P1 | C | One winner | New |
| TC-CONC-03 | Parallel check-ins (TC-ATT-17) + check-in vs leave-approval same morning race | E | P1 | C | Single consistent day state | New |
| TC-CONC-04 | Parallel work-log creates breaching 24h cap in aggregate | E | P1 | C | Cap holds or clean rejects | New |
| TC-CONC-05 | DB assertions pack: partial-unique pending correction, unique balance month, unique assignment — direct duplicate INSERTs fail at DB level | E | P1 | D | IntegrityError | New |
| TC-CONC-06 | Cascade/PROTECT/SET_NULL pack (TC-USR-09, TC-PROJ-06) verified by row counts | E | P1 | D | As designed | New |

## TC-PROD — Production verification, READ-ONLY (High)
| ID | Scenario | Type | Pri | Level | Expected | Existing |
|---|---|---|---|---|---|---|
| TC-PROD-01 | Confirm authoritative URL (matriflow vs legacy 4t12 hostname — Q-14), GET / serves SPA, deep link /attendance serves index, hashed assets immutable-cached | P | P0 | PR | 200s as designed | New |
| TC-PROD-02 | GET /api/health/ → {status:ok, database:ok}; Django admin /admin/ loads styled (WhiteNoise) | P | P0 | PR | As stated | New |
| TC-PROD-03 | Login with sanctioned test account only (no data mutation); /auth/me/ role+permissions sane; logout | P | P1 | PR | As stated | New |
| TC-PROD-04 | Security posture with DEBUG=false: HTTPS redirect, secure cookie flags, HSTS, X-Frame-Options DENY, nosniff (headers inspection) | P | P1 | PR | Present | New |
| TC-PROD-05 | Render: latest deploy build log shows npm ci + vite build + collectstatic; start runs migrate; Postgres plan/expiry date confirmed with owner (free = 30 days) | E | P0 | PR (console/log review) | Healthy pipeline; expiry risk actioned | New |
| TC-PROD-06 | Kathmandu clock: today/server_time from an authenticated sanctioned read (records/today/) matches KTM date regardless of Render region | E | P1 | PR | As stated | New |
| TC-PROD-07 | No test data created/deleted in production during verification (audit reviewed_by/records before-after counts) | N | P0 | PR | Zero mutation | New |

Coverage note: groups AUTH/USR/ROLE/ATT/BRK/CALC/CORR/LEAVE/LVBAL/PROJ/ASGN/LOG have partial automated coverage (76 tests); DASH/XCUT/UI/CONC/PROD are catalogue-only. Priority order for automation candidates after first execution: TC-DASH-03, TC-ATT-12, TC-ROLE-02 matrix, TC-LEAVE-07, TC-AUTH-10/11.
