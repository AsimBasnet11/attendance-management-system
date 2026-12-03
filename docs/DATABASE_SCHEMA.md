# Database schema

The system uses a normalised relational schema. SQLite is the default for local use;
PostgreSQL is supported with the same models. All primary keys are `BigAutoField`
(`bigint`) unless noted.

> Source of truth: `backend/apps/*/models.py`. Run `python manage.py migrate` to create
> the schema and `python manage.py sqlmigrate <app> <migration>` to inspect the SQL.

---

## Entity overview

| Table | App | Purpose |
|---|---|---|
| `accounts_role` | accounts | Configurable role (bundle of permissions) |
| `accounts_user` | accounts | Custom user (extends `AbstractUser`) |
| `accounts_role_permissions` | accounts | M2M: role ↔ Django permission |
| `attendance_attendance` | attendance | One attendance row per user per day |
| `attendance_attendancecorrection` | attendance | Missed-attendance correction requests |
| `leaves_leavebalance` | leaves | Monthly entitlement + manual adjustments |
| `leaves_leaverequest` | leaves | Leave requests and their approval status |
| `projects_project` | projects | Projects |
| `projects_projectassignment` | projects | User ↔ project membership with history |
| `worklogs_worklog` | worklogs | Daily work log per user/project |

Django also creates its own framework tables (`auth_permission`, `django_content_type`,
`django_admin_log`, `django_session`, `token_blacklist_*`). The project reuses
`auth_permission` / `django_content_type` as the permission catalogue.

---

## accounts_role

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `name` | varchar(60) | unique |
| `slug` | varchar(60) | unique, slug |
| `description` | varchar(255) | blank |
| `is_system` | boolean | default false; system roles cannot be deleted |
| `created_at` | datetime | auto |
| `updated_at` | datetime | auto |

**M2M:** `permissions` → `auth_permission` (table `accounts_role_permissions`).

**Custom permission:** `accounts.manage_roles`.

---

## accounts_user

Extends Django `AbstractUser` (so it includes `username`, `password`, `first_name`,
`last_name`, `is_staff`, `is_active`, `is_superuser`, `date_joined`, `last_login`).

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `username` | varchar(150) | unique |
| `email` | varchar(254) | unique, lower-cased on save |
| `employee_code` | varchar(20) | unique; auto-generated `EMP0001`… when blank |
| `role_id` | bigint | FK → `accounts_role`, `PROTECT`, nullable |
| `phone` | varchar(20) | blank |
| `department` | varchar(80) | blank |
| `designation` | varchar(80) | blank |
| `date_of_joining` | date | nullable |
| `password` | varchar(128) | hashed |
| `is_active`, `is_staff`, `is_superuser` | boolean | flags |

**Ordering:** `first_name, last_name, username`.
**Permission resolution:** `get_all_permissions()` unions Django's base permissions with
the user's role permissions; `has_perm()` checks that set (superusers always pass).

---

## attendance_attendance

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `user_id` | bigint | FK → user, `CASCADE` |
| `date` | date | required |
| `check_in` | datetime | nullable |
| `check_out` | datetime | nullable |
| `break_in` | datetime | nullable |
| `break_out` | datetime | nullable |
| `total_work_minutes` | positive int | default 0, computed |
| `total_break_minutes` | positive int | default 0, accumulated |
| `status` | varchar(20) | present / half_day / absent / on_leave / holiday |
| `source` | varchar(20) | auto / manual / correction / leave |
| `note` | text | blank |
| `created_at`, `updated_at` | datetime | auto |

**Constraints**
- `unique_attendance_per_user_day`: unique(`user_id`, `date`)
- `checkout_after_checkin`: `check_out IS NULL OR check_in IS NULL OR check_out >= check_in`
- `breakout_after_breakin`: `break_out IS NULL OR break_in IS NULL OR break_out >= break_in`

**Indexes:** `(date, status)`, `(user_id, date)`.
**Custom permissions:** `attendance.view_all_attendance`, `attendance.manage_attendance`.
**Computation:** on every save, `calculate()` recomputes `total_work_minutes` and
`status` (skipped for `on_leave`).

---

## attendance_attendancecorrection

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `user_id` | bigint | FK → user, `CASCADE` |
| `date` | date | required, not future |
| `requested_check_in` | datetime | nullable |
| `requested_check_out` | datetime | nullable |
| `reason` | text | required, ≥ 10 chars |
| `status` | varchar(20) | pending / approved / rejected |
| `reviewed_by_id` | bigint | FK → user, `SET_NULL`, nullable |
| `reviewed_at` | datetime | nullable |
| `review_note` | text | blank |
| `attendance_id` | bigint | FK → attendance, `SET_NULL`, nullable |
| `created_at`, `updated_at` | datetime | auto |

**Constraints**
- `one_pending_correction_per_user_day`: unique(`user_id`, `date`) **where status = 'pending'`
- `correction_checkout_after_checkin`: `requested_check_out IS NULL OR requested_check_in IS NULL OR requested_check_out >= requested_check_in`

**Index:** `(status, date)`.
**Custom permission:** `attendance.review_correction`.
**Approval effect:** creates or updates the `attendance_attendance` row, sets
`source = correction`, recomputes totals, and links `attendance_id`.

---

## leaves_leavebalance

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `user_id` | bigint | FK → user, `CASCADE` |
| `year` | positive int | required |
| `month` | small int | 1–12 |
| `full_entitlement` | small int | default 1 |
| `half_entitlement` | small int | default 1 |
| `adjustment_full_days` | int | default 0 (signed) |
| `adjustment_half_days` | int | default 0 (signed) |
| `created_at`, `updated_at` | datetime | auto |

**Constraint:** `unique_balance_per_user_month`: unique(`user_id`, `year`, `month`).
**Custom permission:** `leaves.manage_leave_balance`.
**Derived (not stored):** `full_days_used`, `half_days_used`, `full_available`,
`half_available` are computed from approved leave requests at read time.

---

## leaves_leaverequest

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `user_id` | bigint | FK → user, `CASCADE` |
| `leave_type` | varchar(20) | full_day / half_day / extra |
| `start_date` | date | required |
| `end_date` | date | required, ≥ start_date |
| `half_day_period` | varchar(20) | first_half / second_half (half-day only) |
| `days` | decimal(5,1) | computed on save |
| `reason` | text | required, ≥ 10 chars |
| `status` | varchar(20) | pending / approved / rejected / cancelled |
| `reviewed_by_id` | bigint | FK → user, `SET_NULL`, nullable |
| `reviewed_at` | datetime | nullable |
| `review_note` | text | blank |
| `created_at`, `updated_at` | datetime | auto |

**Constraint:** `leave_end_after_start`: `end_date >= start_date`.
**Indexes:** `(status, start_date)`, `(user_id, status)`.
**Custom permissions:** `leaves.view_all_leave`, `leaves.approve_leave`.
**Approval effect:** writes `attendance` rows with status `on_leave` and
`source = leave` for each date in the range.

---

## projects_project

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `code` | varchar(20) | unique, upper-cased |
| `name` | varchar(150) | required |
| `description` | text | blank |
| `client` | varchar(150) | blank |
| `status` | varchar(20) | active / on_hold / completed |
| `start_date` | date | nullable |
| `end_date` | date | nullable, ≥ start_date |
| `manager_id` | bigint | FK → user, `SET_NULL`, nullable |
| `created_by_id` | bigint | FK → user, `SET_NULL`, nullable |
| `created_at`, `updated_at` | datetime | auto |

**Index:** `(status)`.
**Custom permissions:** `projects.view_all_projects`, `projects.assign_project`.
**Delete rule:** blocked (`PROTECT`) when the project has work logs.

---

## projects_projectassignment

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `project_id` | bigint | FK → project, `CASCADE` |
| `user_id` | bigint | FK → user, `CASCADE` |
| `project_role` | varchar(80) | default `Member` |
| `is_active` | boolean | default true |
| `assigned_by_id` | bigint | FK → user, `SET_NULL`, nullable |
| `assigned_on` | datetime | auto |
| `unassigned_on` | datetime | nullable |

**Constraint:** `unique_project_member`: unique(`project_id`, `user_id`).
**Indexes:** `(user_id, is_active)`, `(project_id, is_active)`.
**History:** unassigning sets `is_active = false` and `unassigned_on`; the row is kept.

---

## worklogs_worklog

| Column | Type | Constraints |
|---|---|---|
| `id` | bigint | PK |
| `user_id` | bigint | FK → user, `CASCADE` |
| `project_id` | bigint | FK → project, `PROTECT` |
| `date` | date | required, not future |
| `hours` | decimal(4,2) | 0 < hours ≤ 24 |
| `description` | text | required, ≥ 10 chars |
| `created_at`, `updated_at` | datetime | auto |

**Constraint:** `unique_worklog_per_user_project_day`: unique(`user_id`, `project_id`, `date`).
**Indexes:** `(user_id, date)`, `(project_id, date)`.
**Custom permissions:** `worklogs.view_all_worklogs`, `worklogs.manage_worklogs`.
**Validation:** active assignment (or manager/manage permission); daily total ≤ 24h;
no logging against completed projects.

---

## Referential integrity summary

- Deleting a **user** cascades to their attendance, corrections, leave balances,
  leave requests, project assignments and work logs.
- Deleting a **role** is blocked while users reference it (`PROTECT`).
- Deleting a **project** is blocked while work logs reference it (`PROTECT`).
- Reviewers (`reviewed_by`) and managers/creators use `SET_NULL` so history survives
  when a staff account is removed.
