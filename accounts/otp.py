"""
One-time passwords sent by SMS, stored in the session.

- Codes are generated with the `secrets` module (cryptographically secure).
- Each code expires after OTP_TTL_SECONDS and allows OTP_MAX_ATTEMPTS tries.
- If Twilio is not configured and DEBUG is on, the code is written to the
  server log instead of being sent, so the project runs without Twilio.
"""
import logging
import secrets

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

logger = logging.getLogger(__name__)

OTP_TTL_SECONDS = 120
OTP_MAX_ATTEMPTS = 5


class OTPError(Exception):
    pass


def _twilio_configured():
    return all([settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_PHONE_NUMBER])


def send_sms(phone, body):
    if not _twilio_configured():
        if settings.DEBUG:
            logger.warning('Twilio not configured; SMS to %s: %s', phone, body)
            return
        raise OTPError('SMS sending is not configured.')
    from twilio.rest import Client
    client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    client.messages.create(body=body, from_=settings.TWILIO_PHONE_NUMBER, to=f'+91{phone}')


def issue(session, purpose, phone):
    """Create a code for `purpose` ('register' or 'reset'), store it, send it."""
    code = f'{secrets.randbelow(900000) + 100000}'
    session[f'otp_{purpose}'] = {
        'code': code,
        'phone': phone,
        'created_at': timezone.now().isoformat(),
        'attempts': 0,
    }
    send_sms(phone, f'Your OTP code is {code}')


def verify(session, purpose, submitted_code):
    """Return the phone number the code was sent to, or raise OTPError."""
    key = f'otp_{purpose}'
    data = session.get(key)
    if not data:
        raise OTPError('Your session has expired. Please start again.')

    created_at = parse_datetime(data['created_at'])
    if (timezone.now() - created_at).total_seconds() > OTP_TTL_SECONDS:
        session.pop(key, None)
        raise OTPError('The OTP has expired. Please request a new one.')

    if data['attempts'] >= OTP_MAX_ATTEMPTS:
        session.pop(key, None)
        raise OTPError('Too many wrong attempts. Please request a new OTP.')

    if not secrets.compare_digest(str(submitted_code or ''), data['code']):
        data['attempts'] += 1
        session[key] = data
        raise OTPError('Invalid OTP. Please try again.')

    session.pop(key, None)
    return data['phone']
