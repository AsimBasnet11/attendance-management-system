# Attendly — BUG REPORT  (Phase 2)

| Field | Value |
|---|---|
| Project | Attendly — Attendance Management System |
| Phase | Phase 2 — Django Backend Unit Testing |
| Date | 2026-12-21 |
| Source | STATIC_ANALYSIS_REPORT.md items SA-07, SA-08, SA-09, SA-11, SA-12, SA-27 + one newly confirmed validation inconsistency found by TC-LVBAL-08. Each bug below was first reproduced by a failing automated test (Phase 2 run R2: 114 tests, 10 failures + 1 error), then fixed, then verified green in the full 190-test suite. |

## BUG-01 — Dashboard leave balance ignores approved usage [Medium] (was SA-07 / Phase 0 F-01)
- Location: backend/apps/core/views.py DashboardSummaryView.get — reads LeaveBalance.full_available/half_available without attaching derived usage; the model properties subtract instance attributes full_days_used/half_days_used which default to 0.
- Reproduced by: apps.core.tests_phase2 test_dashboard_leave_balance_matches_current_endpoint_after_approval (employee approves a full-day leave for today; /leave-balances/current/ correctly reports 0 available while the dashboard reported 1).
- Impact: employees see a full extra day/half-day on the dashboard after using it; screens disagree.
- Fix: call attach_usage(balance) (apps.leaves.services) on the fetched balance before building my_leave_balance.
- Verification: regression test passes; dashboard and current-endpoint values now match (available and used).

## BUG-02 — Manual break-pair edits could never reduce total_break_minutes [Medium] (was SA-08 / Phase 0 F-06)
- Location: backend/apps/attendance/models.py Attendance.calculate uses max(stored_total, pair_minutes) to preserve legacy accumulated totals — correct for legacy rows, but an admin shortening/removing a break pair kept the inflated stored total forever.
- Reproduced by: apps.attendance.tests_phase2 test_manual_edit_shortening_break_reduces_break_total (60m break shortened to 30m still reported 60m / work understated by 30m).
- Fix: AttendanceSerializer.update resets total_break_minutes to 0 when break_in/break_out are present in validated_data, so calculate() recomputes authoritatively from the edited pair. Service-driven breaks (check-out auto-close, break-out) are untouched; legacy rows without pair edits keep max() semantics (pinned by test_legacy_stored_total_larger_than_pair_is_preserved). Note: an initial view-level fix was discarded during Phase 2 because DRF re-fetches the instance in update() — the serializer-level fix is on the instance that actually saves.
- Verification: regression test passes (30m break, 510 work minutes); full suite green.

## BUG-03 — change_user-only role could reset a superuser password [Medium] (was SA-09 / Phase 0 F-12)
- Location: backend/apps/accounts/views.py UserViewSet — set-password shared the accounts.change_user gate with profile edits.
- Reproduced by: apps.accounts.tests_phase2 test_change_user_only_role_cannot_reset_superuser_password (outsider with only accounts.change_user direct permission reset the superuser password, 200).
- Impact: privilege escalation to full account takeover for anyone granted profile-edit rights.
- Fix: set-password now requires accounts.manage_roles (its own get_permissions branch); frontend Users.jsx reset button gate aligned to manage_roles (the button was previously gated on can(change_user)). Administrator role (all permissions) and superusers are unaffected; normal admins can still reset employee passwords.
- Verification: regression test returns 403 and the superuser password still logs in; admin reset happy-path and weak-password tests pass; frontend builds.

## BUG-04 — System-role slug could be renamed via API, breaking role seeding [Medium] (was SA-11)
- Location: backend/apps/accounts/serializers.py RoleSerializer (slug writable); seeding/sync key on slug (apps/accounts/roles.ensure_roles, sync_roles command).
- Reproduced by: apps.accounts.tests_phase2 test_system_role_slug_cannot_be_changed (PATCH supervisor slug → 200 pre-fix).
- Impact: next migrate/sync would seed a duplicate supervisor role; permissions split unpredictably.
- Fix: RoleSerializer.validate rejects slug changes on is_system roles (400 with field error); custom-role slug edits remain allowed (pinned by test).
- Verification: regression + custom-role tests pass.

## BUG-05 — Leave-balance adjustments and entitlements unbounded [Medium] (was SA-12)
- Location: backend/apps/leaves/models.py adjustment_* (plain IntegerField) + LeaveBalanceSerializer (no range validation).
- Reproduced by: apps.leaves.tests_phase2 test_balance_adjustment_bounds (adjustments of ±999999 and entitlement 9999 accepted, 200 pre-fix).
- Impact: absurd entitlements/availability; quota intent defeated by typo or misuse (endpoint is admin-gated, hence Medium not High).
- Fix: LeaveBalanceSerializer.validate bounds adjustments to [−366, 366] and entitlements to [0, 366] with field errors. Ordinary adjustments (+2 etc.) unaffected (pinned).
- Verification: regression test passes (400s on out-of-range, 200 on valid adjustment).

## BUG-06 — Password changes did not revoke existing refresh tokens [Medium] (was SA-27, part)
- Location: backend/apps/accounts/serializers.py ChangePasswordSerializer.save and backend/apps/accounts/views.py UserViewSet.set_password — neither touched the SimpleJWT blacklist.
- Reproduced by: test_change_password_revokes_existing_refresh_tokens and test_admin_set_password_revokes_target_refresh_tokens (old refresh token still exchanged for new access tokens after the password changed).
- Impact: a stolen/old refresh token survives the victim changing their password (up to the 7-day refresh lifetime) — incident response via password reset was ineffective for existing sessions.
- Fix: new blacklist_user_refresh_tokens(user) helper (accounts/serializers.py) blacklists every outstanding unexpired refresh token via BlacklistedToken.get_or_create; called after both self-service change and admin reset. Current access tokens expire naturally (≤60m); the user simply logs in again with the new password (frontend interceptor already redirects to /login when refresh fails).
- Verification: both regression tests pass (old refresh → 401; new password login → 200). Login throttling (the other half of SA-27) was NOT implemented — it needs a policy choice (limits) and is listed as unresolved in the execution report.

## BUG-07 — Invalid month on leave-balances list returned 200 for unprivileged callers [Low] (new in Phase 2)
- Location: backend/apps/leaves/views.py LeaveBalanceViewSet.list — year/month validation was inside the view_all_leave permission branch, so employees passing month=13 got an empty 200 instead of the structured 400 every other list endpoint returns for bad date/month params.
- Reproduced by: apps.leaves.tests_phase2 test_invalid_month_on_balances_list_is_400 (employee assertion failed pre-fix).
- Fix: validate year/month whenever both params are present (400 field error); the pre-create sweep for all active users remains gated to view_all_leave callers.
- Verification: regression test passes for admin and employee callers.

## Related fixes carried in (Phase 1, re-verified by new permanent tests in Phase 2)
- SA-02 malformed user_id int() → 500 on attendance/worklog PATCH: permanent tests test_malformed_user_id_patch_is_400_not_500 in both apps now pin the 400 behaviour.
- SA-01 demo credentials in production bundle (frontend): Phase 2 backend suite does not cover the bundle; the Phase 1 dist-scan evidence stands. A CI bundle scan is recommended (unresolved list).

## Bugs NOT reproduced as defects (behaviour pinned by tests, owner to confirm intent)
- Check-in-only correction approval creates the attendance record (present, 0 minutes) — correct per service guard design.
- Weekend calendar days inside leave ranges count toward days and receive on_leave attendance; half-day leave marks the full attendance day on_leave (Q-05/Q-06).
- Updating a worklog after unassignment from its project is rejected (400).
- Legacy stored break totals larger than the current pair are preserved when the pair itself is not edited (by design, BUG-02 preserves this).
- Cross-user worklog delete returns 404 (queryset hiding) rather than 403.

## Severity summary
Confirmed and fixed in Phase 2: 6 Medium (BUG-01..06), 1 Low (BUG-07). No Critical or High product bugs were confirmed by the backend unit suite. Unresolved failures: none in the suite (190/190 pass); open non-bug items are enumerated in BACKEND_TEST_EXECUTION_REPORT.md §6 (SA-05 framework EOL remains the top item for the next phase). All fixes are in the local working tree (uncommitted, alongside Phase 1 fixes): accounts serializers/views, attendance serializers, core views, leaves serializers/views, frontend Users.jsx gate — no migrations required (makemigrations --check clean).
