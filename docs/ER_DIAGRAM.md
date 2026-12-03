# Entity-relationship diagram

Rendered with Mermaid. GitHub, VS Code (Mermaid extension) and most Markdown viewers
render this directly.

```mermaid
erDiagram
    ROLE ||--o{ USER : "assigned to"
    ROLE }o--o{ PERMISSION : "grants"

    USER ||--o{ ATTENDANCE : "has"
    USER ||--o{ ATTENDANCE_CORRECTION : "submits"
    USER ||--o{ LEAVE_BALANCE : "owns"
    USER ||--o{ LEAVE_REQUEST : "requests"
    USER ||--o{ PROJECT_ASSIGNMENT : "is assigned"
    USER ||--o{ WORKLOG : "logs"
    USER ||--o{ PROJECT : "manages / creates"

    ATTENDANCE_CORRECTION }o--|| ATTENDANCE : "updates on approval"

    PROJECT ||--o{ PROJECT_ASSIGNMENT : "has members"
    PROJECT ||--o{ WORKLOG : "receives"

    ROLE {
        bigint id PK
        string name UK
        string slug UK
        string description
        bool is_system
    }

    PERMISSION {
        int id PK
        string codename
        string name
        string content_type
    }

    USER {
        bigint id PK
        string username UK
        string email UK
        string employee_code UK
        bigint role_id FK
        string department
        string designation
        bool is_active
    }

    ATTENDANCE {
        bigint id PK
        bigint user_id FK
        date date
        datetime check_in
        datetime check_out
        datetime break_in
        datetime break_out
        int total_work_minutes
        int total_break_minutes
        string status
        string source
    }

    ATTENDANCE_CORRECTION {
        bigint id PK
        bigint user_id FK
        date date
        datetime requested_check_in
        datetime requested_check_out
        string reason
        string status
        bigint reviewed_by_id FK
        bigint attendance_id FK
    }

    LEAVE_BALANCE {
        bigint id PK
        bigint user_id FK
        int year
        int month
        int full_entitlement
        int half_entitlement
        int adjustment_full_days
        int adjustment_half_days
    }

    LEAVE_REQUEST {
        bigint id PK
        bigint user_id FK
        string leave_type
        date start_date
        date end_date
        string half_day_period
        decimal days
        string reason
        string status
        bigint reviewed_by_id FK
    }

    PROJECT {
        bigint id PK
        string code UK
        string name
        string client
        string status
        date start_date
        date end_date
        bigint manager_id FK
        bigint created_by_id FK
    }

    PROJECT_ASSIGNMENT {
        bigint id PK
        bigint project_id FK
        bigint user_id FK
        string project_role
        bool is_active
        datetime assigned_on
        datetime unassigned_on
    }

    WORKLOG {
        bigint id PK
        bigint user_id FK
        bigint project_id FK
        date date
        decimal hours
        string description
    }
```

## Cardinality notes

| Relationship | Cardinality | Rule |
|---|---|---|
| Role → User | 1 : N | A user has at most one role (`PROTECT`) |
| Role ↔ Permission | N : M | A role grants many permissions |
| User → Attendance | 1 : N | Unique per `(user, date)` |
| User → Correction | 1 : N | At most one **pending** correction per `(user, date)` |
| User → LeaveBalance | 1 : N | Unique per `(user, year, month)` |
| User → LeaveRequest | 1 : N | Overlaps with pending/approved are rejected |
| Project → Assignment | 1 : N | Unique per `(project, user)`; history kept |
| Project → WorkLog | 1 : N | `PROTECT` prevents deleting a project with logs |
| Correction → Attendance | N : 1 | Approval links the affected attendance row |
