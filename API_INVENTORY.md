# Attendly — API INVENTORY  (Phase 3)

Base: local dev http://127.0.0.1:8000/api · Vite dev calls the same paths via client.js base URL · production same-origin /api on the Render host. All paths below are relative to /api/. Auth column: JWT = Authorization: Bearer <access> required; Public = no auth. Expected codes are for the success path; error envelope for DRF errors is {detail, errors} (400 validation, 401 unauthenticated/expired, 403 forbidden, 404 not found, 405 method not allowed; unhandled malformed-JSON also 400 envelope). Pagination on list endpoints: {count, next, previous, results}, page_size default 20 max 200.

## Auth (/auth/)
| Method | URL | Auth | Required role/perm | Params/body | Expected |
|---|---|---|---|---|---|
| POST | auth/login/ | Public | — | body {username, password} (username may be email) | 200 {access, refresh, user} |
| POST | auth/refresh/ | Public (refresh token in body) | — | body {refresh} | 200 {access, refresh(rotated)}; 401 if blacklisted/expired |
| POST | auth/logout/ | JWT | any authenticated | body {refresh} | 200 {detail}; 400 if refresh missing |
| GET | auth/me/ | JWT | any authenticated | — | 200 user incl. permissions[] |
| PATCH | auth/me/ | JWT | any authenticated | body subset {first_name,last_name,phone,email} (others ignored) | 200 updated user |
| POST | auth/change-password/ | JWT | any authenticated | body {current_password, new_password} | 200 {detail}; revokes all refresh tokens (BUG-06 fix) |

## Users, Roles, Permissions
| Method | URL | Auth | Required perm | Params/body | Expected |
|---|---|---|---|---|---|
| GET | users/ | JWT | accounts.view_user | query: role,is_active,department,search,ordering,page | 200 paginated (manager+admin) |
| POST | users/ | JWT | accounts.add_user | body {username,email,first_name,last_name,password,role?,employee_code?,phone,department,designation,date_of_joining} | 201 user |
| GET | users/{id}/ | JWT | accounts.view_user | — | 200 user (employee even self → 403; use auth/me/) |
| PUT | users/{id}/ | JWT | accounts.change_user (+manage_roles to change role) | full user body | 200 user |
| PATCH | users/{id}/ | JWT | accounts.change_user | partial user body; self-deactivate/self-role-change → 400 | 200 user |
| DELETE | users/{id}/ | JWT | accounts.delete_user | — (self → 400) | 204; cascades user-owned rows |
| POST | users/{id}/set-password/ | JWT | accounts.manage_roles (BUG-03 fix; was change_user) | body {new_password} | 200 {detail}; revokes target refresh tokens |
| GET | roles/ | JWT | accounts.view_role or manage_roles | search,ordering | 200 paginated |
| POST | roles/ | JWT | accounts.manage_roles | body {name,slug,description,permission_ids[]} | 201 role |
| GET | roles/{id}/ | JWT | view_role/manage_roles | — | 200 role |
| PUT | roles/{id}/ | JWT | accounts.manage_roles | {name,slug,description,permission_ids[]}; system slug rename → 400 (BUG-04) | 200 role |
| PATCH | roles/{id}/ | JWT | accounts.manage_roles | partial role body | 200 role |
| DELETE | roles/{id}/ | JWT | accounts.manage_roles | system role → 400; in-use role → 400 | 204 unused custom role |
| GET | permissions/ | JWT | accounts.manage_roles or view_role | — | 200 {results:[{app,label,permissions[]}]} |

## Attendance (/attendance/)
| Method | URL | Auth | Required perm | Params/body | Expected |
|---|---|---|---|---|---|
| GET | attendance/records/ | JWT | attendance.view_attendance (scoped self unless view_all_attendance) | query: user,status,source,date,date_from,date_to,month,search,ordering | 200 paginated |
| POST | attendance/records/ | JWT | attendance.manage_attendance | body {user_id?,date,check_in?,check_out?,break_in?,break_out?,status?,source?,note?} no future dates | 201 record (duplicate → 400) |
| GET | attendance/records/{id}/ | JWT | view_attendance (scoped) | — | 200 own/team record; other → 404 without view_all |
| PUT | attendance/records/{id}/ | JWT | manage_attendance | full record body; owner change → 400; break-pair edit recomputes total (BUG-02) | 200 record |
| PATCH | attendance/records/{id}/ | JWT | manage_attendance | partial record body | 200 record |
| DELETE | attendance/records/{id}/ | JWT | manage_attendance | — | 204 |
| GET | attendance/records/today/ | JWT | view_attendance gate on viewset list actions* | — | 200 {date, server_time, record|null} |
| POST | attendance/records/check-in/ | JWT | self-service (own today) | optional body ignored | 200 record; duplicate/on-leave → 400 |
| POST | attendance/records/check-out/ | JWT | self-service | — | 200 record; no check-in → 400 |
| POST | attendance/records/break-in/ | JWT | self-service | — | 200 record; no check-in/after out/second → 400 |
| POST | attendance/records/break-out/ | JWT | self-service | — | 200 record; no open break → 400 |
| GET | attendance/corrections/ | JWT | attendance.view_attendancecorrection (scoped own unless review_correction) | query: status,user,date,date_from,date_to,mine=true,search | 200 paginated |
| POST | attendance/corrections/ | JWT | attendance.add_attendancecorrection | body {date, requested_check_in?|requested_check_out?, reason≥10} one pending/user/day | 201 pending correction |
| GET | attendance/corrections/{id}/ | JWT | view_attendancecorrection (scoped) | — | 200 correction |
| DELETE | attendance/corrections/{id}/ | JWT | view_attendancecorrection + owner + pending | — | 204 (hard delete); non-pending → 400 |
| GET | attendance/corrections/summary/ | JWT | view_attendancecorrection (scoped counts) | — | 200 {pending,approved,rejected,total} |
| POST | attendance/corrections/{id}/approve/ | JWT | attendance.review_correction | body {note?} | 200 correction; writes/updates Attendance (source=correction) |
| POST | attendance/corrections/{id}/reject/ | JWT | attendance.review_correction | body {note?} | 200 correction; no attendance change |
| PUT/PATCH | attendance/corrections/{id}/ | JWT | — | method not in http_method_names | 405 |

*The records viewset gates non-create actions on view_attendance, which every active user holds via baseline, and scopes querysets to self without view_all_attendance.

## Leave (/leaves/, /leave-balances/)
| Method | URL | Auth | Required perm | Params/body | Expected |
|---|---|---|---|---|---|
| GET | leaves/ | JWT | leaves.view_leaverequest (scoped own unless view_all_leave) | query: status,user,leave_type,start_date,date_from,date_to,mine=true | 200 paginated |
| POST | leaves/ | JWT | leaves.add_leaverequest (+approve_leave to create for user_id) | body {leave_type,start_date,end_date,half_day_period?,reason≥10,user_id?} ≤90d, overlap+quota checked | 201 pending request, days computed |
| GET | leaves/{id}/ | JWT | view_leaverequest (scoped) | — | 200 request |
| PUT | leaves/{id}/ | JWT | leaves.change_leaverequest + own + pending | full leave body | 200 request |
| PATCH | leaves/{id}/ | JWT | change_leaverequest + own + pending | partial leave body | 200 request |
| DELETE | leaves/{id}/ | JWT | change_leaverequest + own + pending | soft-cancel | 204, status=cancelled |
| POST | leaves/{id}/approve/ | JWT | leaves.approve_leave | body {note?} | 200 approved; writes on_leave Attendance per calendar day; quota rechecked |
| POST | leaves/{id}/reject/ | JWT | leaves.approve_leave | body {note?} | 200 rejected |
| GET | leave-balances/ | JWT | leaves.view_leavebalance (scoped own unless view_all_leave) | query: user,year,month (both → validation 400, sweep-create for view_all) | 200 paginated with derived used/available |
| GET | leave-balances/{id}/ | JWT | view_leavebalance (scoped) | — | 200 balance |
| PUT | leave-balances/{id}/ | JWT | leaves.manage_leave_balance | {full_entitlement,half_entitlement,adjustment_full_days,adjustment_half_days} bounded ±366/0–366 (BUG-05) | 200 balance |
| PATCH | leave-balances/{id}/ | JWT | manage_leave_balance | partial balance body | 200 balance |
| POST/DELETE | leave-balances/… | JWT | — | http methods restricted to GET/PUT/PATCH | 405 |
| GET | leave-balances/current/ | JWT | view_leavebalance | — | 200 current KTM-month balance (auto-created) |

## Projects (/projects/)
| Method | URL | Auth | Required perm | Params/body | Expected |
|---|---|---|---|---|---|
| GET | projects/ | JWT | projects.view_project (assigned-only unless view_all_projects) | query: status,manager,search,ordering | 200 paginated |
| POST | projects/ | JWT | projects.add_project | body {code(unique,upper),name,description?,client?,status?,start_date?,end_date?,manager_id?} | 201 project |
| GET | projects/{id}/ | JWT | view_project (scoped) | — | 200 project incl. active assignments+member_count |
| PUT | projects/{id}/ | JWT | projects.change_project | full project body | 200 project |
| PATCH | projects/{id}/ | JWT | change_project | partial project body | 200 project |
| DELETE | projects/{id}/ | JWT | projects.delete_project | blocked 400 when worklogs exist | 204 otherwise (assignments cascade) |
| GET | projects/{id}/assignments/ | JWT | view_project (scoped) | — | 200 bare array of active assignments |
| POST | projects/{id}/assign/ | JWT | projects.assign_project | body {user_id, project_role?} active user only | 201 created / 200 reactivated member |
| POST | projects/{id}/unassign/ | JWT | projects.assign_project | body {user_id} | 200 {detail}; non-member → 400 |
| GET | projects/{id}/available-users/ | JWT | view_project (scoped) | — | 200 bare array of unassigned active users |

## Work logs (/worklogs/)
| Method | URL | Auth | Required perm | Params/body | Expected |
|---|---|---|---|---|---|
| GET | worklogs/ | JWT | worklogs.view_worklog (scoped own unless view_all_worklogs) | query: user,project,date,date_from,date_to,month,search,ordering | 200 paginated |
| POST | worklogs/ | JWT | worklogs.add_worklog | body {project_id, date(no future), hours(0< h ≤24, ≤24/day total), description≥10, user_id?(manage_worklogs only)}; assignment required unless project manager/manage | 201 worklog |
| GET | worklogs/{id}/ | JWT | view_worklog (scoped) | — | 200 own/team log |
| PUT | worklogs/{id}/ | JWT | worklogs.change_worklog + own-or-manage | full worklog body; owner change → 400 | 200 worklog |
| PATCH | worklogs/{id}/ | JWT | change_worklog + own-or-manage | partial worklog body | 200 worklog |
| DELETE | worklogs/{id}/ | JWT | worklogs.delete_worklog + own-or-manage | — | 204 |

## Core & system
| Method | URL | Auth | Required perm | Params/body | Expected |
|---|---|---|---|---|---|
| GET | dashboard/summary/ | JWT | any authenticated (sections omitted without perms) | — | 200 role-shaped summary |
| GET | health/ | Public | — | — | 200 {status:ok, service, database:ok}; 503 when DB down (function view also answers other methods — characterised, see execution report) |
| GET | (root /) | Public | — | — | 200 built SPA index (production) or JSON banner (dev without build) |
| GET | admin/ | Session (Django admin) | staff/superuser via admin | — | 302 → admin login for anonymous |

Notes: (1) List endpoints accept page/page_size (max 200), search, ordering per viewset fields. (2) Invalid date/month query values on date-filtered lists → 400 field error, never 500. (3) All IDs in paths are integers; nonexistent or non-numeric → 404 envelope (integration-tested). (4) Unknown paths under /api/ → 404 JSON envelope (BUG-08 fix, Phase 3); unknown non-API paths fall through to the SPA.
