from django.apps import AppConfig
from django.db import DatabaseError
from django.db.backends.signals import connection_created
from django.dispatch import receiver


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"


@receiver(connection_created)
def configure_sqlite_connection(sender, connection, **kwargs):
    """Reduce writer contention on the default SQLite deployment.

    WAL lets readers continue while a writer is active, and the longer busy
    timeout gives concurrent writers a chance to finish instead of failing
    immediately. Both settings are harmless no-ops for PostgreSQL.
    """
    if connection.vendor != "sqlite":
        return
    try:
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA busy_timeout=30000;")
    except DatabaseError:
        # A read-only or non-standard SQLite database must not break startup.
        pass
