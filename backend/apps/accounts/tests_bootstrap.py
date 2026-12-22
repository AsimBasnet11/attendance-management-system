"""Regression tests for first-admin bootstrapping (migration + command)."""

import importlib

from django.apps import apps as django_apps
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.accounts.models import Role, User


def make_plain_user(username):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="Str0ng@Pass7",
        employee_code=username.upper().replace("_", "-")[:20],
        role=None,
    )


class BootstrapMigrationTests(TestCase):
    def test_sole_user_is_promoted_by_migration_function(self):
        user = make_plain_user("boot_sole")
        self.assertIsNone(user.role)
        self.assertFalse(user.is_superuser)

        migration = importlib.import_module(
            "apps.accounts.migrations.0002_bootstrap_first_admin"
        )
        migration.bootstrap_first_admin(django_apps, None)

        user.refresh_from_db()
        self.assertEqual(user.role.slug, "administrator")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)

    def test_migration_is_noop_when_multiple_users_exist(self):
        first = make_plain_user("boot_a")
        make_plain_user("boot_b")

        migration = importlib.import_module(
            "apps.accounts.migrations.0002_bootstrap_first_admin"
        )
        migration.bootstrap_first_admin(django_apps, None)

        first.refresh_from_db()
        self.assertIsNone(first.role)
        self.assertFalse(first.is_superuser)


class BootstrapAdminCommandTests(TestCase):
    def test_command_promotes_named_user(self):
        user = make_plain_user("boot_cmd")
        call_command("bootstrap_admin", user.username)
        user.refresh_from_db()
        self.assertEqual(user.role.slug, "administrator")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_active)

    def test_command_without_username_promotes_sole_user(self):
        user = make_plain_user("boot_only")
        call_command("bootstrap_admin")
        user.refresh_from_db()
        self.assertEqual(user.role.slug, "administrator")

    def test_command_without_username_requires_exactly_one_user(self):
        make_plain_user("boot_one")
        make_plain_user("boot_two")
        with self.assertRaises(CommandError):
            call_command("bootstrap_admin")

    def test_command_unknown_username_errors(self):
        with self.assertRaises(CommandError):
            call_command("bootstrap_admin", "no_such_user")


class BootstrapEarliestUserMigrationTests(TestCase):
    def _run_migration_0003(self):
        migration = importlib.import_module(
            "apps.accounts.migrations.0003_bootstrap_earliest_user_if_no_admin"
        )
        migration.bootstrap_earliest_user(django_apps, None)

    def test_promotes_earliest_active_when_no_admin_exists(self):
        inactive_first = make_plain_user("boot3_inactive_first")
        inactive_first.is_active = False
        inactive_first.save(update_fields=["is_active"])
        active_second = make_plain_user("boot3_active_second")
        make_plain_user("boot3_third")

        self._run_migration_0003()

        active_second.refresh_from_db()
        self.assertEqual(active_second.role.slug, "administrator")
        self.assertTrue(active_second.is_superuser)
        inactive_first.refresh_from_db()
        self.assertIsNone(inactive_first.role)

    def test_noop_when_a_superuser_exists(self):
        make_plain_user("boot3_plain")
        User.objects.create_superuser(
            username="boot3_root",
            email="boot3_root@example.com",
            password="Str0ng@Pass7",
            employee_code="BOOT3ROOT",
        )
        self._run_migration_0003()
        plain = User.objects.get(username="boot3_plain")
        self.assertIsNone(plain.role)
        self.assertFalse(plain.is_superuser)

    def test_noop_when_administrator_role_user_exists(self):
        admin = make_plain_user("boot3_existing_admin")
        admin.role = Role.objects.get(slug="administrator")
        admin.save(update_fields=["role"])
        plain = make_plain_user("boot3_plain2")

        self._run_migration_0003()

        plain.refresh_from_db()
        self.assertIsNone(plain.role)
        self.assertFalse(plain.is_superuser)
