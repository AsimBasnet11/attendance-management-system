"""Reset the four system roles to the permission defaults defined in code.

Usage:
    python manage.py sync_roles

Administrator always receives every permission. Custom (non-system) roles are
left untouched.
"""
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand

from apps.accounts.models import Role
from apps.accounts.roles import ROLE_DEFINITIONS


class Command(BaseCommand):
    help = "Reset the built-in system roles to their default permissions."

    def handle(self, *args, **options):
        all_perms = list(Permission.objects.select_related("content_type"))
        by_code = {f"{p.content_type.app_label}.{p.codename}": p for p in all_perms}

        for slug, definition in ROLE_DEFINITIONS.items():
            role = Role.objects.filter(slug=slug).first()
            if not role:
                self.stdout.write(self.style.WARNING(f"Role '{slug}' not found; run migrations first."))
                continue
            if definition["permissions"] == "__all__":
                role.permissions.set(all_perms)
            else:
                wanted = [by_code[c] for c in definition["permissions"] if c in by_code]
                role.permissions.set(wanted)
            self.stdout.write(
                self.style.SUCCESS(
                    f"Synced {role.name}: {role.permissions.count()} permissions."
                )
            )

        self.stdout.write(self.style.SUCCESS("System roles synchronised."))
