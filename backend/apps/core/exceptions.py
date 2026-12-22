from django.db import OperationalError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Return a consistent error envelope: {detail, errors}."""
    if isinstance(exc, OperationalError) and "database is locked" in str(exc).lower():
        return Response(
            {
                "detail": "The server is busy. Please try again.",
                "errors": None,
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    response = exception_handler(exc, context)
    if response is None:
        return response

    data = response.data
    detail = "Request failed."
    errors = None

    if isinstance(data, dict):
        if "detail" in data and len(data) == 1:
            raw_detail = data["detail"]
            if isinstance(raw_detail, (list, tuple)) and raw_detail:
                detail = str(raw_detail[0])
            else:
                detail = str(raw_detail)
        else:
            errors = data
            # Build a readable message from the first field error.
            for field, messages in data.items():
                if isinstance(messages, (list, tuple)) and messages:
                    detail = f"{field}: {messages[0]}"
                    break
                if isinstance(messages, str):
                    detail = f"{field}: {messages}"
                    break
    elif isinstance(data, (list, tuple)) and data:
        detail = str(data[0])
        errors = {"non_field_errors": data}

    response.data = {"detail": detail, "errors": errors}
    return response
