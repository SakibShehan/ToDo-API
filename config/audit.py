import logging

audit_logger = logging.getLogger("todo_api.audit")


def log_event(event, request=None, user=None, outcome="success", **details):
    """Write one audit event. Pass IDs and field names only, never passwords, tokens or content."""
    actor = user if user is not None else getattr(request, "user", None)
    user_id = actor.pk if actor is not None and getattr(actor, "is_authenticated", False) else None
    audit_logger.info(
        event,
        extra={
            "audit": {
                "event": event,
                "outcome": outcome,
                "user_id": user_id,
                # REMOTE_ADDR only. Do not trust X-Forwarded-For unless your proxy setup is configured
                "ip": request.META.get("REMOTE_ADDR") if request is not None else None,
                **details,
            }
        },
    )