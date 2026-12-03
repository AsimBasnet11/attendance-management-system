from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Return a consistent error envelope: {detail, errors}."""
    response = exception_handler(exc, context)
    if response is None:
        return response

    data = response.data
    detail = "Request failed."
    errors = None

    if isinstance(data, dict):
        if "detail" in data and len(data) == 1:
            detail = str(data["detail"])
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
