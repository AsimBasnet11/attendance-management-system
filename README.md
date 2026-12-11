# Attendly — Attendance Management System

A complete, locally hosted attendance management system for a team of ~30–35 people.
It combines daily attendance with breaks, monthly leave balances, missed-attendance
corrections with supervisor approval, projects with assignments, and daily work logs —
all behind configurable role-based access control.

- **Backend:** Django 5 + Django REST Framework, JWT auth, SQLite (default) or PostgreSQL
- **Frontend:** React 18 + Vite + React Router + Axios, custom responsive CSS
- **Tests:** 64 backend tests (accounts, attendance, leave, projects, work logs)

---

## Table of contents

1. [Features](#features)
2. [Roles & permissions](#roles--permissions)
3. [Business rules](#business-rules)
4. [Architecture](#architecture)
5. [Project structure](#project-structure)
6. [Quick start](#quick-start)
7. [Environment variables](#environment-variables)
8. [Demo accounts](#demo-accounts)
9. [Running tests](#running-tests)
10. [PostgreSQL via Docker](#postgresql-via-docker)
11. [Documentation](#documentation)

---

## Features

### Attendance
- One attendance record per user per day (enforced by a unique constraint).
- Self check-in / check-out and multiple breaks (break-in / break-out).
- Break minutes accumulate across every break taken in the day.
- Work minutes are computed as `(check-out − check-in) − total break minutes`.
- Automatic status: **Present** (≥ 7h), **Half day** (≥ 4h), **Absent** (< 4h),
  plus **On leave** and **Holiday**.
- Monthly personal history and a team register for supervisors.
- Manual add/edit for attendance managers.

### Missed-attendance corrections
- Employees submit a correction for a past date with the correct times and a reason.
- Only one pending correction per user per day.
- A supervisor approves or rejects; approval creates/updates the attendance record
  and recomputes totals automatically.
- Employees can cancel their own pending requests.

### Leave
- Every user gets **1 full day + 1 half day per calendar month**.
- Additional / long leave can be requested and approved outside the quota.
- Usage is derived from **approved** leave requests (never a stored counter), so the
  balance can never drift.
- Overlap and availability are validated before a request is accepted.
- Approving leave writes **On leave** attendance records for each day in the range.
- Administrators can adjust a month's entitlement with a signed full/half-day adjustment.

### Projects & work logs
- Projects with code, client, manager, status and timeline.
- Active/inactive assignments with history (unassigning keeps history).
- Daily work logs tied to a user and project.
- Work logs require an active assignment (project managers and work-log managers are exempt).
- Validation: no duplicate user/project/day, max 24h per user per day, no future dates,
  and no logs on completed projects.

### Administration
- Create users, assign one role, reset passwords, activate/deactivate.
- Edit roles and toggle individual permissions from a grouped permission matrix.
- Administrator always holds every permission; system roles are seeded automatically.

---

## Roles & permissions

| Capability | Administrator | Supervisor | Project / Work Log Manager | Employee |
|---|:---:|:---:|:---:|:---:|
| Own attendance (check-in/out, breaks) | ✅ | ✅ | — | ✅ |
| View all attendance / team register | ✅ | ✅ | — | — |
| Review attendance corrections | ✅ | ✅ | — | — |
| Submit missed-attendance correction | ✅ | ✅ | — | ✅ |
| Own leave & balance | ✅ | — | — | ✅ |
| Approve leave / view all balances | ✅ | — | — | — |
| View / manage projects & assignments | ✅ | — | ✅ | view assigned |
| Add / manage all work logs | ✅ | — | ✅ | own logs |
| Manage users & roles | ✅ | — | view users | — |

> Permissions are enforced by the API on every request, not only hidden in the UI.
> `Supervisor` intentionally does **not** have leave, project or user-management access.
> `Administrator` is the only role that approves leave by default.

The four system roles are created by a `post_migrate` hook. If you change the defaults in
`backend/apps/accounts/roles.py`, run `python manage.py sync_roles` to re-apply them
(Administrator always receives every permission; custom roles are untouched).

---

## Business rules

| Rule | Default | Where configured |
|---|---|---|
| Full-day threshold | 480 minutes (8h) | `WORK_DAY_MINUTES` |
| Half-day threshold | 240 minutes (4h) | `HALF_DAY_MINUTES` |
| Monthly full-day leave | 1 | `MONTHLY_FULL_LEAVE` |
| Monthly half-day leave | 1 | `MONTHLY_HALF_LEAVE` |
| Max work-log hours per day | 24 | `MAX_WORKLOG_HOURS` |
| Access token lifetime | 60 minutes | `JWT_ACCESS_MINUTES` |
| Refresh token lifetime | 7 days | `JWT_REFRESH_DAYS` |

> **Timezone matters.** `DJANGO_TIME_ZONE` must match the office's local timezone.
> It controls `today`, date filters and how a manually typed time is interpreted.
> A mismatch (for example a server on `Asia/Kolkata` while the office is in Nepal,
> `Asia/Kathmandu`) shifts every entered time by 15 minutes.

**Attendance calculation**

```
total_break_minutes = sum of every completed break in the day
total_work_minutes  = max(0, (check_out - check_in) - total_break_minutes)
status = present   if total_work_minutes >= 420
         half_day  if total_work_minutes >= 240
         absent    otherwise
```

**Leave calculation**

```text
half_day -> 0.5 day
full_day / extra -> inclusive number of calendar days
full_available = full_entitlement + adjustment_full_days - full_days_used
half_available = half_entitlement + adjustment_half_days - half_days_used
```

---

## Architecture

```text
┌───────────────────────┐        HTTPS / JSON        ┌────────────────────────────┐
│  React SPA (Vite)     │  ───────────────────────▶  │  Django REST Framework     │
│  localhost:5173       │  ◀───────────────────────  │  localhost:8000/api        │
└───────────────────────┘     JWT bearer tokens      └─────────────┬──────────────┘
                                                                   │
                                                     ┌─────────────▼──────────────┐
                                                     │  SQLite (default) or       │
                                                     │  PostgreSQL (Docker)       │
                                                     └────────────────────────────┘
```

- **Auth:** SimpleJWT access/refresh tokens with rotation and blacklisting.
- **Authorization:** custom `Role` model with a many-to-many link to Django permissions;
  `User.has_perm` resolves role permissions directly so changes apply immediately.
- **API:** DRF viewsets with filtering, search, ordering and page-number pagination.
- **Frontend:** permission-aware routing and navigation; the sidebar only shows modules
  the signed-in user can access.

---

## Project structure

```text
attendance management system/
├── backend/
│   ├── apps/
│   │   ├── accounts/        # User, Role, auth, users/roles/permissions API
│   │   ├── attendance/      # Attendance, AttendanceCorrection, clock services
│   │   ├── leaves/          # LeaveBalance, LeaveRequest, approval services
│   │   ├── projects/        # Project, ProjectAssignment, assign/unassign
│   │   ├── worklogs/        # WorkLog + validation
│   │   └── core/            # dashboard, permissions, pagination, seed/sync commands
│   ├── config/              # settings, urls, wsgi/asgi
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/             # axios client + token refresh
│   │   ├── components/      # layout, UI kit, protected routes, project modal
│   │   ├── context/         # auth + toast providers
│   │   ├── hooks/           # list/detail data hooks
│   │   ├── pages/           # Login, Dashboard, Attendance, Corrections, Leave, WorkLogs, Projects, ProjectDetail, Users, Roles
│   │   ├── utils/           # date/time/format helpers
│   │   ├── App.jsx
│   │   └── styles.css
│   ├── package.json
│   └── .env.example
├── docs/
│   ├── DATABASE_SCHEMA.md
│   ├── ER_DIAGRAM.md
│   └── API.md
├── docker-compose.yml       # PostgreSQL service
└── README.md
```

---

## Quick start

### Prerequisites
- Python 3.11+ (tested on 3.12)
- Node.js 18+ and npm

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate            # Windows
# source .venv/bin/activate          # macOS / Linux

pip install -r requirements.txt
copy .env.example .env               # cp on macOS/Linux

python manage.py migrate
python manage.py seed_demo --reset    # optional: 35 users + demo data
python manage.py runserver
```

API runs at **http://127.0.0.1:8000/api/** — health check: `/api/health/`.

### 2. Frontend

In a second terminal:

```powershell
cd frontend
npm install
copy .env.example .env                # cp on macOS/Linux
npm run dev
```

Open **http://127.0.0.1:5173** and sign in with a demo account.

> The frontend reads `VITE_API_URL` (default `http://127.0.0.1:8000/api`).
> CORS for `http://localhost:5173` and `http://127.0.0.1:5173` is enabled by default.

### Production build

```powershell
cd frontend
npm run build                         # outputs frontend/dist
```

### Deploying to Render

The app is prepared for a single Render Web Service (Django serves the built
frontend + API) with Render PostgreSQL — see **[docs/DEPLOY_RENDER.md](docs/DEPLOY_RENDER.md)**
for the step-by-step guide (Blueprint via `render.yaml` or manual setup).


---

## Environment variables

Backend (`backend/.env`):

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | dev key | Django secret (set a long random value) |
| `DJANGO_DEBUG` | `True` | Debug mode |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hosts |
| `DJANGO_TIME_ZONE` | `Asia/Kathmandu` | **Office** timezone — drives `today`, date filters and entered times |
| `DB_ENGINE` | `sqlite` | `sqlite` or `postgres` |
| `POSTGRES_DB/USER/PASSWORD/HOST/PORT` | `attendance`… | PostgreSQL connection |
| `CORS_ALLOWED_ORIGINS` | localhost:5173… | Allowed frontend origins |
| `WORK_DAY_MINUTES` | `480` | Full-day threshold |
| `HALF_DAY_MINUTES` | `240` | Half-day threshold |
| `MONTHLY_FULL_LEAVE` | `1` | Full-day leave per month |
| `MONTHLY_HALF_LEAVE` | `1` | Half-day leave per month |
| `MAX_WORKLOG_HOURS` | `24` | Daily work-log cap |
| `JWT_ACCESS_MINUTES` | `60` | Access token lifetime |
| `JWT_REFRESH_DAYS` | `7` | Refresh token lifetime |

Frontend (`frontend/.env`):

| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_URL` | `http://127.0.0.1:8000/api` | Backend API base URL |

---

## Demo accounts

After `python manage.py seed_demo --reset`:

| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `Admin@12345` |
| Supervisor | `supervisor` | `Password@123` |
| Project / Work Log Manager | `manager` | `Password@123` |
| Employee | `emp01` … `emp32` | `Password@123` |

The seed also creates 5 projects, ~1,500 attendance records, leave requests,
corrections and ~320 work logs so every screen has realistic data.

---

## Running tests

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test
```

Expected: **64 tests, OK**. Coverage includes authentication, RBAC, attendance
calculations, break accumulation, corrections, leave balances/approval, project
assignments, and work-log validation.

---

## PostgreSQL via Docker

The default SQLite setup needs no extra services. For PostgreSQL:

```powershell
docker compose up -d                 # starts postgres on 5432
cd backend
# set DB_ENGINE=postgres in .env (the compose file uses the same defaults)
python manage.py migrate
python manage.py seed_demo --reset
python manage.py runserver
```

`docker-compose.yml` provisions a database named `attendance` with user
`attendance` / password `attendance`, matching `.env.example`.

---

## Documentation

- [Database schema](docs/DATABASE_SCHEMA.md) — tables, columns, constraints, indexes
- [ER diagram](docs/ER_DIAGRAM.md) — Mermaid entity-relationship diagram
- [API reference](docs/API.md) — endpoints, permissions, payloads, examples
