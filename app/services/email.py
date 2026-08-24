"""Email service for hotel reservation confirmations."""

from __future__ import annotations

import re
import smtplib
from email.message import EmailMessage

from app.config import get_settings
from app.logging_config import get_logger

log = get_logger(__name__)


def normalize_email(email: str) -> str:
    """Convert Markdown/mailto email into a plain email address."""

    if not email:
        return ""

    email = email.strip()

    # Example:
    # [user@gmail.com](mailto:user@gmail.com)
    match = re.search(
        r"\[([^\]]+@[^\]]+)\]\(\s*mailto:([^)]+)\)",
        email,
        re.IGNORECASE,
    )

    if match:
        return match.group(2).strip()

    if email.lower().startswith("mailto:"):
        email = email[7:].strip()

    return email


def send_reservation_confirmation(reservation) -> bool:
    """Send a reservation confirmation email."""

    settings = get_settings()

    recipient = normalize_email(str(reservation.email))

    if not recipient:
        raise ValueError("Reservation does not contain an email address.")

    if not settings.smtp_username:
        raise RuntimeError("SMTP_USERNAME is not configured.")

    if not settings.smtp_password:
        raise RuntimeError("SMTP_PASSWORD is not configured.")

    sender = settings.email_from or settings.smtp_username

    message = EmailMessage()

    message["Subject"] = (
        f"ABC Hotel Reservation Confirmation - "
        f"{reservation.confirmation_number}"
    )

    message["From"] = sender
    message["To"] = recipient

    message.set_content(
        f"""Dear {reservation.guest_name},

Thank you for choosing ABC Hotel.

Your reservation has been confirmed.

Reservation Details
-------------------

Confirmation Number: {reservation.confirmation_number}

Guest Name: {reservation.guest_name}

Room Type: {reservation.room_type_id}

Check-in: {reservation.check_in.strftime("%B %d, %Y")}

Check-out: {reservation.check_out.strftime("%B %d, %Y")}

Number of Nights: {reservation.nights}

Number of Guests: {reservation.guests}

Nightly Rate: ₹{reservation.rate_nightly:,.2f}

Status: {reservation.status.value.upper()}

Special Requests: {reservation.special_requests or "None"}

We look forward to welcoming you to ABC Hotel.

Best regards,
ABC Hotel
Virtual Receptionist
"""
    )

    log.info(
        "Sending reservation confirmation %s to %s",
        reservation.confirmation_number,
        recipient,
    )

    with smtplib.SMTP(
        settings.smtp_host,
        settings.smtp_port,
        timeout=30,
    ) as smtp:

        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()

        smtp.login(
            settings.smtp_username,
            settings.smtp_password,
        )

        smtp.send_message(message)

    log.info(
        "Reservation confirmation email sent successfully: %s",
        reservation.confirmation_number,
    )

    return True