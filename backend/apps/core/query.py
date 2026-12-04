"""Validated query-string helpers shared by the list endpoints."""
from datetime import date

from rest_framework.exceptions import ValidationError


def date_param(params, key):
    """Return a parsed date, or None when the parameter is absent."""
    value = params.get(key)
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationError({key: "Enter a valid date in YYYY-MM-DD format."})


def month_param(params, key="month"):
    """Return (year, month) for a YYYY-MM parameter, or None when absent."""
    value = params.get(key)
    if not value:
        return None
    try:
        year_text, month_text = value.split("-")
        year, month = int(year_text), int(month_text)
        if not 1 <= month <= 12:
            raise ValueError
        return year, month
    except (AttributeError, TypeError, ValueError):
        raise ValidationError({key: "Enter a valid month in YYYY-MM format."})
