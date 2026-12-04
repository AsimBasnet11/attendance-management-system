"""Default role definitions and idempotent role bootstrapping."""

from django.contrib.auth.models import Permission

# Every active user gets these self-service permissions regardless of role.
# Roles then add their own extra permissions on top of this baseline.
BASELINE_PERMISSIONS = [
    "attendance.view_attendance",
    "attendance.add_attendancecorrection",
    "attendance.view_attendancecorrection",
    "leaves.view_leaverequest",
    "leaves.add_leaverequest",
    "leaves.change_leaverequest",
    "leaves.view_leavebalance",
    "projects.view_project",
    "worklogs.view_worklog",
    "worklogs.add_worklog",
    "worklogs.change_worklog",
    "worklogs.delete_worklog",
]

ROLE_DEFINITIONS = {
    "administrator": {
        "name": "Administrator",
        "description": "Full access to users, roles, attendance, leave, projects and work logs.",
        "permissions": "__all__",
    },
    "supervisor": {
        "name": "Supervisor",
        "description": "Reviews team attendance and approves missed-attendance corrections.",
        "permissions": [
            "attendance.view_attendance",
            "attendance.view_all_attendance",
            "attendance.view_attendancecorrection",
            "attendance.review_correction",
        ],
    },
    "project_manager": {
        "name": "Project / Work Log Manager",
        "description": "Manages projects, project assignments and all work logs.",
        "permissions": [
            "projects.view_project",
            "projects.view_all_projects",
            "projects.add_project",
            "projects.change_project",
            "projects.delete_project",
            "projects.view_projectassignment",
            "projects.add_projectassignment",
            "projects.change_projectassignment",
            "projects.delete_projectassignment",
            "projects.assign_project",
            "worklogs.view_worklog",
            "worklogs.view_all_worklogs",
            "worklogs.add_worklog",
            "worklogs.change_worklog",
            "worklogs.delete_worklog",
            "worklogs.manage_worklogs",
            "accounts.view_user",
        ],
    },
    "employee": {
        "name": "Employee",
        "description": "Own attendance, own leave, assigned projects and own daily work logs.",
        "permissions": list(BASELINE_PERMISSIONS),
    },
}


def ensure_roles(apps=None, using=None):
    """Create the four system roles and grant default permissions.

    Administrator always receives every permission so newly added permissions
    are picked up automatically. Customisations made to the other roles are
    preserved once they exist.
    """
    from .models import Role

    all_perms = list(Permission.objects.using(using).select_related("content_type"))
    by_code = {
        f"{p.content_type.app_label}.{p.codename}": p for p in all_perms
    }

    for slug, definition in ROLE_DEFINITIONS.items():
        role, created = Role.objects.using(using).get_or_create(
            slug=slug,
            defaults={
                "name": definition["name"],
                "description": definition["description"],
                "is_system": True,
            },
        )
        if not created:
            continue
        if definition["permissions"] == "__all__":
            role.permissions.set(all_perms)
        else:
            wanted = [by_code[c] for c in definition["permissions"] if c in by_code]
            role.permissions.set(wanted)

    admin_role = Role.objects.using(using).filter(slug="administrator").first()
    if admin_role:
        admin_role.permissions.add(*all_perms)
