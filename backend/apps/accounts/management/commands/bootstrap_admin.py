"""Promote an existing user to administrator (server-shell recovery).

Usage:
    python manage.py bootstrap_admin <username>
    python manage.py bootstrap_admin            # only when exactly one user exists

Use this when a deployment has users but no account can manage users
(the classic symptom: the sole account shows role "Unassigned" and
Django admin refuses it). The migration 0002_bootstrap_first_admin
handles the exactly-one-user case automatically on deploy; this command
covers every other case. It never creates users and never touches
passwords.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User
from apps.accounts.roles import ROLE_DEFINITIONS, ensure_roles


class Command(BaseCommand):
    help = "Promote an existing user to Administrator (role + staff + superuser)."

    def add_arguments(self, parser):
        parser.add_argument(
            "username",
            nargs="?",
            help="Existing username to promote. Omit only when exactly one user exists.",
        )

    def handle(self, *args, **options):
        ensure_roles()

        username = options.get("username")
        if username:
            user = User.objects.filter(username=username).first()
            if user is None:
                raise CommandError(f"No user named {username!r}.")
        else:
            users = list(User.objects.all())
            if len(users) != 1:
                raise CommandError(
                    f"Expected exactly one user, found {len(users)}; "
                    "pass a username explicitly."
                )
            user = users[0]

        admin_role = Role.objects.filter(slug="administrator").first()
        if admin_role is None:  # ensure_roles should have created it
            admin_role = Role.objects.create(
                slug="administrator",
                name=ROLE_DEFINITIONS["administrator"]["name"],
                description=ROLE_DEFINITIONS["administrator"]["description"],
                is_system=True,
            )

        user.role = admin_role
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.save(update_fields=["role", "is_staff", "is_superuser", "is_active"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Promoted {user.username} to Administrator (staff and superuser)."
            )
        )
