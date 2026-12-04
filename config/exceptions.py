from rest_framework.views import exception_handler


def _flatten(data):
    """Turn DRF's nested error data into one readable string."""
    if isinstance(data, dict):
        parts = []
        for field, messages in data.items():
            text = _flatten(messages)
            # "detail" and "non_field_errors" are general errors, so skip the field prefix
            if field in ("detail", "non_field_errors"):
                parts.append(text)
            else:
                parts.append(f"{field}: {text}")
        return " ".join(parts)
    if isinstance(data, (list, tuple)):
        return " ".join(_flatten(item) for item in data)
    return str(data)


def custom_exception_handler(exc, context):
    # Let DRF build its standard response first (it handles 400, 401, 403, 404, 405, ...)
    response = exception_handler(exc, context)

    if response is not None:
        response.data = {
            "error": _flatten(response.data),
            "code": response.status_code,
        }
    return response