"""Database helpers for the SQLite-backed deployment."""
import random
import time
from functools import wraps

from django.db import OperationalError


def retry_on_db_lock(func):
    """Retry a write operation when SQLite reports a transient write lock.

    SQLite permits one writer at a time. Under concurrent check-ins or
    approvals a request can lose the race and receive "database is locked"
    even though a short retry would succeed. The retry sits outside the
    transaction so every attempt starts from a clean state.
    """
    attempts = 5

    @wraps(func)
    def wrapper(*args, **kwargs):
        for attempt in range(attempts):
            try:
                return func(*args, **kwargs)
            except OperationalError as exc:
                message = str(exc).lower()
                if "database is locked" not in message or attempt == attempts - 1:
                    raise
                time.sleep(0.05 * (2 ** attempt) + random.uniform(0, 0.05))

    return wrapper
