"""Promote the earliest active user when no administrator exists at all.

Migration 0002 handles the exactly-one-user database. This migration
covers the remaining lockout shape: a database with several user rows
(seeded, inactive, or leftover accounts) but zero administrator-role
users and zero superusers, so nobody can manage users through the UI
or Django admin. It promotes the earliest-created active account
(falling back to the earliest account overall) to Administrator +
staff + superuser. If any administrator or superuser already exists,
it does nothing. Reverse is a no-op (never demote on rollback).
"""

from django.db import migrations


def bootstrap_earliest_user(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Role = apps.get_model("accounts", "Role")

    admin_role, _created = Role.objects.get_or_create(
        slug="administrator",
        defaults={
            "name": "Administrator",
            "description": "Full access to users, roles, attendance, leave, projects and work logs.",
            "is_system": True,
        },
    )

    if User.objects.filter(is_superuser=True).exists():
        return
    if User.objects.filter(role=admin_role).exists():
        return

    target = (
        User.objects.filter(is_active=True).order_by("date_joined", "id").first()
        or User.objects.order_by("date_joined", "id").first()
    )
    if target is None:
        return

    target.role = admin_role
    target.is_staff = True
    target.is_superuser = True
    target.save(update_fields=["role", "is_staff", "is_superuser"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_bootstrap_first_admin"),
    ]

    operations = [
        migrations.RunPython(bootstrap_earliest_user, migrations.RunPython.noop),
    ]
