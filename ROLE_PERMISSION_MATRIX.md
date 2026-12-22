# Attendly — ROLE-PERMISSION MATRIX  (Phase 4, actual implementation)

Derived from backend/apps/accounts/roles.py (system roles), User.get_all_permissions() (baseline + direct + group + role union; superuser bypass; inactive = nothing), and verified endpoint-by-endpoint in apps.core.tests_phase4 + accounts/tests_phase4 (35 tests, all passing after VULN-01 fix). ✓ = allowed, ✗ = denied (403; detail reads of others' rows often 404 by queryset scoping), own = self records only.

| Capability | Administrator (role) | Superuser (any role) | Supervisor | Project/WorkLog Mgr | Employee | No-role user | Inactive |
|---|---|---|---|---|---|---|---|
| Login / /me / change own password | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ (login 400; tokens 401) |
| Own attendance check-in/out/breaks | ✓ | ✓ | ✓ | ✓ (baseline) | ✓ | ✓ | ✗ |
| View team attendance (all users) | ✓ | ✓ | ✓ | ✗ own only | ✗ own only | ✗ own only | ✗ |
| Manual attendance create/edit/delete | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Submit missed-attendance correction | ✓ | ✓ | ✓ | ✓ (baseline) | ✓ | ✓ | ✗ |
| Approve/reject corrections | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Own leave request + cancel/edit pending | ✓ | ✓ | ✓ (baseline — see Note 1) | ✓ (baseline) | ✓ | ✓ | ✗ |
| View all leave / balances | ✓ | ✓ | ✗ own only | ✗ own only | ✗ own only | ✗ own only | ✗ |
| Approve/reject leave | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Adjust leave balances (manage_leave_balance) | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| View projects | ✓ all | ✓ all | assigned only | ✓ all | assigned only | assigned only | ✗ |
| Create/edit/delete projects | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Assign/unassign project members | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| View worklogs | ✓ all | ✓ all | own only (Note 1) | ✓ all | own only | own only | ✗ |
| Create worklog | ✓ any (manage) | ✓ | assigned projects (Note 1) | ✓ any (manage) | assigned only | assigned only | ✗ |
| Edit/delete others' worklogs | ✓ (manage) | ✓ | ✗ | ✓ (manage) | ✗ | ✗ | ✗ |
| List users | ✓ | ✓ | ✗ | ✓ read-only | ✗ | ✗ | ✗ |
| Create/edit/delete users | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Reset any user's password (set-password) | ✓ (manage_roles) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| List/view roles + permissions matrix | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Create/edit/delete roles | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |

Notes:
1. BASELINE EFFECT (the Phase 0 Q-03 issue, now pinned by tests): every ACTIVE user — including Supervisor and Manager — receives BASELINE_PERMISSIONS (own attendance view, correction submit/view, own leave view/add/change + own balance view, assigned-project view, own worklog view/add/change/delete). Consequences verified in Phase 4: supervisors CAN file/view their own leave, see assigned projects, and create/edit/delete their own worklogs on assigned projects; managers CAN check in and submit their own corrections. They do NOT gain the restricted/manager-level functions in the rows above (no view_all_*, no manage_*, no approvals, no project creation/assignment). This matches the recorded project decision ("new supervisors/managers get self-service baseline") and the pre-existing test test_supervisor_gets_baseline_self_service, but contradicts the README role matrix (Supervisor shown with no leave/projects/worklogs). OWNER DECISION REQUIRED (Q-03): keep baseline-for-all (update README) or restructure baseline per role (supervisor = attendance-only self-service). No code change made in Phase 4 pending that answer.
2. Superuser bypass is total (has_perm short-circuit) even with an Employee role attached — verified. Administrator ROLE (non-superuser) holds every permission via ensure_roles re-granting all permissions on migrate; editing that role's permissions via API takes effect immediately for non-superusers (SA-11/F-13 family; slug itself is now immutable for system roles).
3. Permission changes apply immediately to existing access tokens: role/direct grants are resolved from the DB per request, not baked into the JWT (verified: removing review_correction mid-session → next approve attempt 403; re-granting → 200). Frontend permission lists refresh on next /me/ load.
4. Inactive users: permission union is empty, login is refused, pre-existing access tokens 401, and (after VULN-01 fix) refresh tokens 401. Deleted users: access + refresh both 401.
