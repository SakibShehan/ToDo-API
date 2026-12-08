import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("todo_api.errors")


def _flatten(data):
    """Turn DRF's nested error data into one readable string."""
    if isinstance(data, dict):
        parts = []
        for field, messages in data.items():
            text = _flatten(messages)
            if field in ("detail", "non_field_errors"):
                parts.append(text)
            else:
                parts.append(f"{field}: {text}")
        return " ".join(parts)
    if isinstance(data, (list, tuple)):
        return " ".join(_flatten(item) for item in data)
    return str(data)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    # Known error (validation, 401, 404, 405, ...) -> reshape into our format
    if response is not None:
        data = response.data
        if isinstance(data, dict) and "detail" in data:
            message = str(data["detail"])
        else:
            message = _flatten(data)
        response.data = {"error": message, "code": response.status_code}
        return response

    # Unknown error -> log the details on the server, return a generic message
    logger.exception("Unhandled exception in %s", context["view"].__class__.__name__)
    return Response({"error": "Internal server error", "code": 500}, status=500)