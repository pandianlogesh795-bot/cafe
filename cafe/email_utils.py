import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger("cafe")


def send_booking_confirmation_email(booking) -> bool:
    """
    Send a reservation confirmation email to the booking owner.
    Returns True if sent successfully, False otherwise.
    Never raises so admin actions or saves are not disrupted by mail failures.
    """
    recipient = getattr(booking.user, "email", "")
    if not recipient:
        logger.warning(
            "Skipping booking confirmation email for booking #%s: user has no email.",
            booking.pk,
        )
        return False

    customer_name = (
        booking.user.get_full_name()
        or booking.user.first_name
        or recipient.split("@")[0]
    )
    dish_line = (
        f"Preferred Dish: {booking.menu_item.name}\n" if booking.menu_item else ""
    )

    subject = f"Brew & Bite — Table Reservation Confirmed (#{booking.pk})"
    message = (
        f"Hello {customer_name},\n\n"
        f"Great news! Your table reservation at Brew & Bite has been confirmed.\n\n"
        f"Reservation Details:\n"
        f"- Reference ID: #{booking.pk}\n"
        f"- Date: {booking.date:%d %b %Y}\n"
        f"- Time: {booking.time:%I:%M %p}\n"
        f"- Guests: {booking.guests}\n"
        f"- Phone: {booking.phone}\n"
        f"{dish_line}\n"
        f"We look forward to welcoming you!\n\n"
        f"Warm regards,\n"
        f"Brew & Bite Cafe Team"
    )

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )
        return True
    except Exception:
        logger.exception(
            "Failed to send confirmation email for booking #%s.",
            booking.pk,
        )
        return False
