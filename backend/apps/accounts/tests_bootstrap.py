"""Regression tests for first-admin bootstrapping (migration + command)."""

import importlib

from django.apps import apps as django_apps
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.accounts.models import User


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
