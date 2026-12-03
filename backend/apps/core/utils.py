from datetime import date, datetime, time, timedelta

from django.utils import timezone


def today():
    return timezone.localdate()


def combine(date_value, time_value):
    """Combine a date and time into a timezone-aware datetime."""
    if not date_value or not time_value:
        return None
    naive = datetime.combine(date_value, time_value)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def minutes_between(start, end):
    """Whole minutes between two datetimes; never negative."""
    if not start or not end:
        return 0
    return max(0, int((end - start).total_seconds() // 60))


def month_bounds(day=None):
    day = day or today()
    start = day.replace(day=1)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    return start, end


def daterange(start, end):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def format_minutes(minutes):
    if minutes is None:
        return "0h 00m"
    hours, mins = divmod(int(minutes), 60)
    return f"{hours}h {mins:02d}m"
