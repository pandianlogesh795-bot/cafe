import logging

from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from .email_utils import send_booking_confirmation_email
from .models import LoginHistory, TableBooking

logger = logging.getLogger("cafe")


def parse_browser_name(user_agent: str) -> str:
    """
    Parse a readable browser name from HTTP_USER_AGENT.
    Order matters because Edge and Opera user agents also contain 'Chrome' and 'Safari'.
    """
    if not user_agent:
        return "Unknown"

    ua = user_agent.lower()
    if "edg/" in ua or "edge/" in ua:
        return "Edge"
    if "opr/" in ua or "opera" in ua:
        return "Opera"
    if "chrome/" in ua or "crios/" in ua:
        return "Chrome"
    if "firefox/" in ua or "fxios/" in ua:
        return "Firefox"
    if "safari/" in ua and "chrome/" not in ua:
        return "Safari"
    return "Unknown"


@receiver(user_logged_in, dispatch_uid="cafe_log_user_login")
def record_login_history(sender, request, user, **kwargs):
    """
    Save a LoginHistory row on every successful login.
    Uses REMOTE_ADDR directly (never X-Forwarded-For, which can be spoofed).
    Wrapped in try/except so a logging error can never block login.
    """
    try:
        ip_address = request.META.get("REMOTE_ADDR") if request is not None else None
        user_agent = (
            request.META.get("HTTP_USER_AGENT", "") if request is not None else ""
        )
        browser = parse_browser_name(user_agent)

        full_name = ""
        if hasattr(user, "get_full_name"):
            full_name = (user.get_full_name() or "").strip()
        if not full_name:
            full_name = (
                getattr(user, "first_name", "")
                or getattr(user, "username", "")
                or ""
            ).strip()

        email = (getattr(user, "email", "") or "").strip()

        LoginHistory.objects.create(
            user=user,
            name=full_name[:200],
            email=email[:254],
            login_time=timezone.now(),
            ip_address=ip_address or None,
            browser=browser,
            user_agent=user_agent,
        )
    except Exception:
        logger.exception("Failed to record LoginHistory for user pk=%s", getattr(user, "pk", None))


@receiver(pre_save, sender=TableBooking, dispatch_uid="cafe_track_booking_status")
def track_previous_booking_status(sender, instance, **kwargs):
    """Store previous status on the instance before save to detect pending -> confirmed transitions."""
    if instance.pk:
        previous = (
            TableBooking.objects.filter(pk=instance.pk)
            .values_list("status", flat=True)
            .first()
        )
        instance._previous_status = previous
    else:
        instance._previous_status = None


@receiver(post_save, sender=TableBooking, dispatch_uid="cafe_send_booking_confirmed_email")
def notify_on_booking_confirmed(sender, instance, created, **kwargs):
    """Send confirmation email ONLY when status transitions from pending to confirmed."""
    if created:
        return
    previous_status = getattr(instance, "_previous_status", None)
    if (
        previous_status == TableBooking.STATUS_PENDING
        and instance.status == TableBooking.STATUS_CONFIRMED
    ):
        send_booking_confirmation_email(instance)
