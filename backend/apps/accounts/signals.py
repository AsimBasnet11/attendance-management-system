from django.apps import apps as django_apps
from django.contrib.auth.management import create_permissions
from django.db.models.signals import post_migrate
from django.dispatch import receiver


@receiver(post_migrate, dispatch_uid="accounts.ensure_system_roles")
def create_system_roles(sender, apps=None, using=None, **kwargs):
    if sender.name != "apps.accounts":
        return
    # Make sure permissions for every app exist before linking them.
    for app_config in django_apps.get_app_configs():
        create_permissions(app_config, using=using, verbosity=0)

    from .roles import ensure_roles

    ensure_roles(using=using)
