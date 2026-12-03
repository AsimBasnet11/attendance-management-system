# API reference

Base URL: `http://127.0.0.1:8000/api/`

All endpoints (except `/auth/login/`, `/auth/refresh/` and `/health/`) require a
JWT access token:

```http
Authorization: Bearer <access_token>
```

## Conventions

- **Pagination:** `?page=1&page_size=20` (max 200). List responses:
  `{ "count": n, "next": url|null, "previous": url|null, "results": [...] }`
- **Filtering:** declared fields per resource (e.g. `?status=pending`).
- **Search:** `?search=term`.
- **Ordering:** `?ordering=-date`.
- **Errors:** `{ "detail": "human readable", "errors": { "field": ["message"] } }`
  (`errors` is `null` when the failure is a single message).

---

## Authentication

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/auth/login/` | `{username, password}` | Returns `{access, refresh, user}`; username **or email** accepted |
| POST | `/auth/refresh/` | `{refresh}` | Rotates and returns a new `{access, refresh}` |
| POST | `/auth/logout/` | `{refresh}` | Blacklists the refresh token |
| GET | `/auth/me/` | — | Current user incl. `permissions[]` |
| PATCH | `/auth/me/` | `{first_name,last_name,phone,email}` | Update own profile |
| POST | `/auth/change-password/` | `{current_password,new_password}` | Change own password |

**Login example**

```bash
curl -X POST http://127.0.0.1:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin@12345"}'
```

```json
{
  "access": "eyJ…",
  "refresh": "eyJ…",
  "user": {
    "id": 1,
    "username": "admin",
    "full_name": "System Administrator",
    "employee_code": "EMP0001",
    "role_name": "Administrator",
    "permissions": ["accounts.add_user", "attendance.view_all_attendance", "…"]
  }
}
```

---

## Users  `/users/`

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/users/` | `accounts.view_user` | List / search users |
| POST | `/users/` | `accounts.add_user` | Create user |
| GET | `/users/{id}/` | `accounts.view_user` | Retrieve |
| PATCH/PUT | `/users/{id}/` | `accounts.change_user` | Update |
| DELETE | `/users/{id}/` | `accounts.delete_user` | Delete (not self) |
| POST | `/users/{id}/set-password/` | `accounts.change_user` | Admin password reset |

Create payload:

```json
{
  "username": "emp36",
  "first_name": "New",
  "last_name": "Hire",
  "email": "new.hire@example.com",
  "employee_code": "",
  "role": 4,
  "department": "Engineering",
  "designation": "Engineer",
  "password": "StrongPass@123",
  "is_active": true
}
```

`employee_code` is optional — leave it blank to auto-generate `EMP####`.
Changing your own role or deactivating yourself is rejected.

---

## Roles & permissions  `/roles/`, `/permissions/`

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/roles/` | `accounts.view_role` or `accounts.manage_roles` | List roles |
| POST | `/roles/` | `accounts.manage_roles` | Create role |
| PATCH/PUT | `/roles/{id}/` | `accounts.manage_roles` | Update role + permissions |
| DELETE | `/roles/{id}/` | `accounts.manage_roles` | Delete (custom roles only) |
| GET | `/permissions/` | `accounts.manage_roles` or `accounts.view_role` | Grouped permission catalogue |

Update permissions by sending `permission_ids` (list of permission IDs). The response
includes `permissions` as codename strings, e.g. `"attendance.view_all_attendance"`.

```json
{ "name": "Team Lead", "slug": "team-lead", "description": "Leads a squad",
  "permission_ids": [12, 13, 14] }
```

---

## Attendance  `/attendance/records/`

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/attendance/records/` | `attendance.view_attendance` | List (own, or all with `view_all_attendance`) |
| POST | `/attendance/records/` | `attendance.manage_attendance` | Manual create |
| PATCH/PUT | `/attendance/records/{id}/` | `attendance.manage_attendance` | Edit |
| DELETE | `/attendance/records/{id}/` | `attendance.manage_attendance` | Delete |
| GET | `/attendance/records/today/` | `attendance.view_attendance` | Today's record + server time |
| POST | `/attendance/records/check-in/` | `attendance.view_attendance` | Clock in |
| POST | `/attendance/records/check-out/` | `attendance.view_attendance` | Clock out |
| POST | `/attendance/records/break-in/` | `attendance.view_attendance` | Start break |
| POST | `/attendance/records/break-out/` | `attendance.view_attendance` | End break |

Filters: `?user=&status=&source=&date=&month=YYYY-MM&date_from=&date_to=`
Search: employee name / code / username.

**Record shape**

```json
{
  "id": 1506,
  "user": { "id": 5, "full_name": "Aarav Sharma", "employee_code": "EMP0004", "…": "…" },
  "date": "2026-12-03",
  "check_in": "2026-12-03T09:15:00+05:30",
  "check_out": null,
  "break_in": null,
  "break_out": null,
  "total_work_minutes": 0,
  "total_break_minutes": 0,
  "total_work_hours": 0,
  "total_break_hours": 0,
  "status": "present",
  "source": "auto",
  "note": ""
}
```

`/today/` returns `{ date, server_time, record }` where `record` may be `null`.

---

## Attendance corrections  `/attendance/corrections/`

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/attendance/corrections/` | `attendance.view_attendancecorrection` | List (own, or all with `review_correction`) |
| POST | `/attendance/corrections/` | `attendance.add_attendancecorrection` | Submit request |
| DELETE | `/attendance/corrections/{id}/` | `attendance.view_attendancecorrection` | Cancel own pending request |
| GET | `/attendance/corrections/summary/` | `attendance.view_attendancecorrection` | Counts by status |
| POST | `/attendance/corrections/{id}/approve/` | `attendance.review_correction` | Approve & apply |
| POST | `/attendance/corrections/{id}/reject/` | `attendance.review_correction` | Reject |

Submit payload:

```json
{
  "date": "2026-12-02",
  "requested_check_in": "2026-12-02T09:00:00",
  "requested_check_out": "2026-12-02T18:00:00",
  "reason": "I forgot to clock in while visiting a client site."
}
```

Approve/reject payload: `{ "note": "optional reviewer note" }`.
`summary` returns `{ "pending": 3, "approved": 1, "rejected": 0, "total": 4 }`.

---

## Leave  `/leaves/`, `/leave-balances/`

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/leaves/` | `leaves.view_leaverequest` | List (own, or all with `view_all_leave`) |
| POST | `/leaves/` | `leaves.add_leaverequest` | Request leave |
| PATCH/PUT | `/leaves/{id}/` | `leaves.change_leaverequest` | Edit own pending |
| DELETE | `/leaves/{id}/` | `leaves.change_leaverequest` | Cancel own pending |
| POST | `/leaves/{id}/approve/` | `leaves.approve_leave` | Approve |
| POST | `/leaves/{id}/reject/` | `leaves.approve_leave` | Reject |
| GET | `/leave-balances/` | `leaves.view_leavebalance` | List balances (own, or all with `view_all_leave`) |
| GET | `/leave-balances/current/` | `leaves.view_leavebalance` | Current month's balance |
| PATCH | `/leave-balances/{id}/` | `leaves.manage_leave_balance` | Adjust entitlement |

Request payload:

```json
{
  "leave_type": "full_day",
  "start_date": "2026-12-10",
  "end_date": "2026-12-11",
  "half_day_period": "",
  "reason": "Family function out of town."
}
```

`leave_type`: `full_day` | `half_day` | `extra`. For `half_day`, `start_date == end_date`
and `half_day_period` is `first_half` or `second_half`.

Balance shape:

```json
{
  "id": 12, "user": { "…": "…" }, "year": 2026, "month": 12, "period": "2026-12",
  "full_entitlement": 1, "half_entitlement": 1,
  "adjustment_full_days": 0, "adjustment_half_days": 0,
  "full_days_used": 0, "half_days_used": 0,
  "full_available": 1, "half_available": 1
}
```

Adjustment payload: `{ "adjustment_full_days": 1, "adjustment_half_days": -1 }`.

---

## Projects  `/projects/`

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/projects/` | `projects.view_project` | List (assigned, or all with `view_all_projects`) |
| POST | `/projects/` | `projects.add_project` | Create |
| GET | `/projects/{id}/` | `projects.view_project` | Retrieve |
| PATCH/PUT | `/projects/{id}/` | `projects.change_project` | Update |
| DELETE | `/projects/{id}/` | `projects.delete_project` | Delete (blocked if work logs exist) |
| GET | `/projects/{id}/assignments/` | `projects.view_project` | Active members |
| GET | `/projects/{id}/available-users/` | `projects.view_project` | Users not yet assigned |
| POST | `/projects/{id}/assign/` | `projects.assign_project` | Assign member |
| POST | `/projects/{id}/unassign/` | `projects.assign_project` | Remove member |

Create/update payload:

```json
{
  "code": "PRJ-006",
  "name": "Support Portal",
  "client": "Acme",
  "status": "active",
  "start_date": "2026-12-01",
  "end_date": null,
  "manager_id": 3,
  "description": "Customer support portal."
}
```

Assign payload: `{ "user_id": 12, "project_role": "Developer" }`.
Unassign payload: `{ "user_id": 12 }`.

---

## Work logs  `/worklogs/`

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/worklogs/` | `worklogs.view_worklog` | List (own, or all with `view_all_worklogs`) |
| POST | `/worklogs/` | `worklogs.add_worklog` | Create |
| PATCH/PUT | `/worklogs/{id}/` | `worklogs.change_worklog` | Edit own (or any with `manage_worklogs`) |
| DELETE | `/worklogs/{id}/` | `worklogs.delete_worklog` | Delete own (or any with `manage_worklogs`) |

Filters: `?user=&project=&date=&month=YYYY-MM&date_from=&date_to=`.
Search: description / project name / code.

Payload:

```json
{
  "project_id": 2,
  "date": "2026-12-03",
  "hours": "6.5",
  "description": "Implemented the attendance summary endpoint and tests."
}
```

Managers with `worklogs.manage_worklogs` may pass `user_id` to log on behalf of someone.
Validation rejects: unassigned users, duplicates per `(user, project, date)`,
daily totals over 24h, future dates, and completed projects.

---

## Dashboard  `/dashboard/summary/`

`GET` — any authenticated user. Returns a personalised overview:

```json
{
  "date": "2026-12-03",
  "my_attendance_today": { "…": "…" },
  "my_month": { "work_minutes": 1095, "break_minutes": 105, "present_days": 2, "records": 2 },
  "my_leave_balance": { "full_available": 1, "half_available": 1, "full_used": 0, "half_used": 0 },
  "my_pending_corrections": 0,
  "my_pending_leaves": 0,
  "pending_corrections": 3,
  "pending_leaves": 2,
  "team_attendance_today": { "present": 6, "on_leave": 0, "total_active_users": 35 },
  "team_week_worklog_hours": 563.9,
  "user_stats": { "total": 35, "active": 35 }
}
```

Team and approval counts are only meaningful for users whose role can see them.

---

## Health

`GET /api/health/` → `{ "status": "ok", "service": "attendance-management-system" }`
(no authentication).
