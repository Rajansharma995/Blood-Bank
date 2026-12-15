"""Outgoing emails. Failures are logged, never raised, so a mail outage
cannot break registration, approvals or password resets."""

import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def _send(subject, message, recipient):
    try:
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [recipient], fail_silently=False)
        return True
    except Exception:  # noqa: BLE001 - any SMTP/network error
        logger.exception("Failed to send email '%s' to %s", subject, recipient)
        return False


def send_password_reset(email, link):
    minutes = settings.PASSWORD_RESET_TIMEOUT // 60
    return _send(
        "Reset your Blood Bank password",
        f"Hi,\n\nWe received a request to reset your password. Open this link to choose a new one:\n\n"
        f"{link}\n\nThe link expires in {minutes} minutes. If you didn't ask for this, you can ignore this email.",
        email,
    )


def send_verification(user, link):
    days = settings.EMAIL_VERIFICATION_TIMEOUT_DAYS
    return _send(
        "Confirm your Blood Bank email",
        f"Hi {user.name},\n\nThanks for registering. Please confirm your email address by opening this link:\n\n"
        f"{link}\n\nThe link expires in {days} days. If you didn't create an account, you can ignore this email.",
        user.email,
    )


def send_request_approved(blood_request):
    return _send(
        "Your blood request has been approved",
        f"Hi,\n\nYour request for {blood_request.units} unit(s) of {blood_request.blood_group} blood "
        f"for {blood_request.first_name} {blood_request.last_name} at {blood_request.hospital} has been approved. "
        f"Our staff will contact you on {blood_request.phone} shortly.\n"
        + (f"\nNote from staff: {blood_request.staff_note}\n" if blood_request.staff_note else ""),
        blood_request.email,
    )


def send_request_declined(blood_request):
    return _send(
        "Update on your blood request",
        f"Hi,\n\nUnfortunately we can't fulfil your request for {blood_request.units} unit(s) of "
        f"{blood_request.blood_group} blood for {blood_request.first_name} {blood_request.last_name} right now.\n"
        + (f"\nReason: {blood_request.staff_note}\n" if blood_request.staff_note else "")
        + "\nPlease contact us or another blood bank if the need is urgent.",
        blood_request.email,
    )
