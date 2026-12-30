from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from config.audit import log_event


def _channel(request):
    return "api" if request is not None and request.path.startswith("/api/") else "session"


@receiver(user_logged_in)
def on_login(sender, request, user, **kwargs):
    log_event("auth.login", request=request, user=user, channel=_channel(request))


@receiver(user_logged_out)
def on_logout(sender, request, user, **kwargs):
    log_event("auth.logout", request=request, user=user, channel=_channel(request))


@receiver(user_login_failed)
def on_login_failed(sender, credentials, request=None, **kwargs):
    # Only the attempted username is logged. Django already masks the password in `credentials`
    log_event(
        "auth.login",
        request=request,
        outcome="failure",
        channel=_channel(request),
        username=str(credentials.get("username", ""))[:254],
    )