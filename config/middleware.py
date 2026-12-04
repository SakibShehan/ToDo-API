import logging
import time

logger = logging.getLogger("todo_api.requests")


class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()

        response = self.get_response(request)   # runs the rest of the chain, including the view

        duration_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s %s %.1fms",
            request.method,
            request.path,          # path only, so query strings don't leak into logs later
            response.status_code,
            duration_ms,
        )
        return response