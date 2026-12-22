"""Bootstrap the sole existing user as administrator when no admin exists.

Production databases created before roles were seeded can contain exactly
one regular user with role=NULL and neither staff nor superuser flags.
That account can log in but cannot manage users or access Django admin, so
it can never bootstrap itself. This data migration runs automatically on
deploy (the Render start command runs migrate) and promotes that sole
user. It is a no-op in every other case:

* more than one user exists (ambiguous -- use the bootstrap_admin command);
* an administrator-role user or a superuser already exists.

Reverse operations intentionally do nothing: demoting on rollback would
recreate the lockout.
"""

from django.db import migrations


def bootstrap_first_admin(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Role = apps.get_model("accounts", "Role")

    if User.objects.count() != 1:
        return

    user = User.objects.first()
    if user is None:
        return

    admin_role, _created = Role.objects.get_or_create(
        slug="administrator",
        defaults={
            "name": "Administrator",
            "description": "Full access to users, roles, attendance, leave, projects and work logs.",
            "is_system": True,
        },
    )

    user.role = admin_role
    user.is_staff = True
    if not user.is_superuser:
        user.is_superuser = True
    user.save(update_fields=["role", "is_staff", "is_superuser"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(bootstrap_first_admin, migrations.RunPython.noop),
    ]
