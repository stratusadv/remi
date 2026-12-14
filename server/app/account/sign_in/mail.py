from __future__ import annotations

import logging

from python_http_client.exceptions import HTTPError
from sendgrid.helpers.mail import ClickTracking, OpenTracking, TrackingSettings

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from app.account.constants import (
    ACCOUNT_EMAIL_LENGTH_MAX,
    ONE_TIME_CODE_LIFETIME_SECONDS,
    SECONDS_PER_MINUTE,
)
from app.account.tokens import one_time_code_format, one_time_code_is_valid
from app.core.exceptions import EmailUnavailableError
from app.core.mail import MAIL_FAILED_MESSAGE


EMAIL_CHANGE_SUBJECT = 'Confirm your new remi email'
EMAIL_CHANGE_TEMPLATE_HTML = 'account_sign_in/email_change.html'
EMAIL_CHANGE_TEMPLATE_TEXT = 'account_sign_in/email_change.txt'
EMAIL_CHANGED_SUBJECT = 'Your remi email was changed'
EMAIL_CHANGED_TEMPLATE_HTML = 'account_sign_in/email_changed.html'
EMAIL_CHANGED_TEMPLATE_TEXT = 'account_sign_in/email_changed.txt'
ONE_TIME_CODE_EMAIL_SUBJECT = 'Your remi one-time code'
ONE_TIME_CODE_EMAIL_TEMPLATE_HTML = 'account_sign_in/email.html'
ONE_TIME_CODE_EMAIL_TEMPLATE_TEXT = 'account_sign_in/email.txt'
logger = logging.getLogger(__name__)


class UntrackedEmail(EmailMultiAlternatives):
    tracking_settings: TrackingSettings


def _code_context(code: str) -> dict[str, object]:
    if not one_time_code_is_valid(code):
        message = f'only a valid one-time code is emailed, not one of {len(code)} characters'
        raise ValueError(message)

    minutes = ONE_TIME_CODE_LIFETIME_SECONDS // SECONDS_PER_MINUTE
    return {'code': one_time_code_format(code), 'minutes': minutes}


def _untracked_email_build(
    *,
    address: str,
    context: dict[str, object],
    subject: str,
    template_html: str,
    template_text: str,
) -> UntrackedEmail:
    if not 0 < len(address) <= ACCOUNT_EMAIL_LENGTH_MAX:
        message = f'address must be 1 to {ACCOUNT_EMAIL_LENGTH_MAX} characters: {len(address)}'
        raise ValueError(message)

    if address != address.strip():
        message = 'address must arrive stripped'
        raise ValueError(message)

    if 'subject' in context:
        message = f'the subject is passed on its own, not in the context: {context!r}'
        raise ValueError(message)

    if not template_html.endswith('.html'):
        message = f'template_html must name an .html template: {template_html!r}'
        raise ValueError(message)

    if not template_text.endswith('.txt'):
        message = f'template_text must name a .txt template: {template_text!r}'
        raise ValueError(message)

    context_subject = {**context, 'subject': subject}
    body = render_to_string(template_text, context_subject)
    html = render_to_string(template_html, context_subject)
    recipients = [address]

    email = UntrackedEmail(
        subject=subject,
        body=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=recipients,
    )

    click_tracking = ClickTracking(enable=False, enable_text=False)
    open_tracking = OpenTracking(enable=False)

    tracking_settings = TrackingSettings(
        click_tracking=click_tracking,
        open_tracking=open_tracking,
    )

    email.attach_alternative(html, 'text/html')
    email.tracking_settings = tracking_settings

    return email


def _untracked_email_send(email: UntrackedEmail, *, label: str) -> None:
    if len(email.to) != 1:
        message = f'an untracked email goes to one address, not {len(email.to)}'
        raise ValueError(message)

    if label == '':
        message = 'an email is logged by its label'
        raise ValueError(message)

    try:
        email.send()
    except (HTTPError, OSError):
        logger.exception('SendGrid did not confirm the %s email', label)

        raise EmailUnavailableError(MAIL_FAILED_MESSAGE) from None


def email_change_email_send(*, address: str, code: str) -> None:
    if '@' not in address:
        message = 'address must be an email address'
        raise ValueError(message)

    if not one_time_code_is_valid(code):
        message = f'an email change sends only a valid code, not one of {len(code)} characters'
        raise ValueError(message)

    context = _code_context(code)

    email = _untracked_email_build(
        address=address,
        context=context,
        subject=EMAIL_CHANGE_SUBJECT,
        template_html=EMAIL_CHANGE_TEMPLATE_HTML,
        template_text=EMAIL_CHANGE_TEMPLATE_TEXT,
    )

    _untracked_email_send(email, label='email change code')


def email_changed_email_send(*, address: str) -> None:
    if '@' not in address:
        message = 'address must be an email address'
        raise ValueError(message)

    context: dict[str, object] = {}

    email = _untracked_email_build(
        address=address,
        context=context,
        subject=EMAIL_CHANGED_SUBJECT,
        template_html=EMAIL_CHANGED_TEMPLATE_HTML,
        template_text=EMAIL_CHANGED_TEMPLATE_TEXT,
    )

    if email.to != [address]:
        message = 'the email changed notice goes to the previous address alone'
        raise RuntimeError(message)

    try:
        email.send()
    except (HTTPError, OSError):
        logger.exception('SendGrid did not confirm the email changed notice, and the change stands')


def one_time_code_email_send(*, address: str, code: str) -> None:
    if '@' not in address:
        message = 'address must be an email address'
        raise ValueError(message)

    if not one_time_code_is_valid(code):
        message = f'a sign-in email sends only a valid code, not one of {len(code)} characters'
        raise ValueError(message)

    context = _code_context(code)

    email = _untracked_email_build(
        address=address,
        context=context,
        subject=ONE_TIME_CODE_EMAIL_SUBJECT,
        template_html=ONE_TIME_CODE_EMAIL_TEMPLATE_HTML,
        template_text=ONE_TIME_CODE_EMAIL_TEMPLATE_TEXT,
    )

    _untracked_email_send(email, label='one-time code')
