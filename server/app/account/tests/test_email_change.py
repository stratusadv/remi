from __future__ import annotations

import io
import logging
import re
import urllib.error

import pytest
import time_machine

from datetime import UTC, datetime, timedelta
from http.client import HTTPMessage
from typing_extensions import TYPE_CHECKING

from app.account.models import Account
from app.account.sign_in.models import AccountEmailChange, AccountOneTimeCode
from harness.api import (
    ACCOUNT_EMAIL_CHANGE_FINISH_PATH,
    ACCOUNT_EMAIL_CHANGE_PATH,
    ACCOUNT_SIGN_IN_FINISH_PATH,
    ACCOUNT_SIGN_IN_PATH,
    account_create,
    account_get,
    api_post,
)
from harness.sendgrid import SENDGRID_URL

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

    from django.test import Client
    from django.test.client import _MonkeyPatchedWSGIResponse

    from harness.sendgrid import SendgridFake


pytestmark = pytest.mark.django_db
CHANGE_SUBJECT = 'Confirm your new remi email'
CHANGED_SUBJECT = 'Your remi email was changed'
CODE_PATTERN = re.compile(r'[0-9A-HJKMNP-TV-Z]{4}(?:-[0-9A-HJKMNP-TV-Z]{4}){2}')
EMAIL_CURRENT_MESSAGE = 'This account already uses that email.'
EMAIL_FAILED_MESSAGE = 'The email did not send. Try again in a minute.'
EXPIRED_MESSAGE = 'That one-time code expired. Email yourself a new one.'
INVALID_MESSAGE = 'That one-time code is not valid.'

LIMIT_MESSAGE = (
    '5 one-time codes were requested for this account in the last hour. Try again later.'
)

SENDGRID_ERROR_KINDS = ('refused', 'timed_out', 'unreachable')
START = datetime(2026, 11, 20, 19, 0, tzinfo=UTC)
TAKEN_MESSAGE = 'Another account already uses this email.'
UNKNOWN_MESSAGE = 'No remi account uses this email.'


def _change(client: Client, token: str, *, email: str) -> _MonkeyPatchedWSGIResponse:
    assert token.isprintable()
    assert email.isprintable()

    body = {'email': email}
    return api_post(client, ACCOUNT_EMAIL_CHANGE_PATH, body=body, token=token)


def _change_finish(
    client: Client,
    token: str,
    *,
    code: str,
    email: str,
) -> _MonkeyPatchedWSGIResponse:
    assert token.isprintable()
    assert code.isprintable()
    assert email.isprintable()

    body = {'code': code, 'email': email}
    return api_post(client, ACCOUNT_EMAIL_CHANGE_FINISH_PATH, body=body, token=token)


def _code_sent(sendgrid_fake: SendgridFake) -> str:
    assert sendgrid_fake.requests

    texts = _parts(sendgrid_fake, -1)
    found = CODE_PATTERN.findall(texts['text/plain'])

    if len(found) != 1:
        message = f'the email carries {len(found)} one-time codes'
        raise AssertionError(message)

    return found[0]


def _error(response: _MonkeyPatchedWSGIResponse) -> tuple[int, str, str]:
    assert response.status_code >= 400

    error = response.json()['error']
    return response.status_code, error['code'], error['message']


def _parts(sendgrid_fake: SendgridFake, index: int) -> dict[str, str]:
    assert -len(sendgrid_fake.requests) <= index < len(sendgrid_fake.requests)

    content = sendgrid_fake.requests[index].payload['content']

    assert isinstance(content, list)

    return {part['type']: part['value'] for part in content}


def _personalization(sendgrid_fake: SendgridFake, index: int) -> tuple[str, list[str]]:
    assert -len(sendgrid_fake.requests) <= index < len(sendgrid_fake.requests)

    personalizations = sendgrid_fake.requests[index].payload['personalizations']

    assert len(personalizations) == 1

    recipients = [recipient['email'] for recipient in personalizations[0]['to']]
    return personalizations[0]['subject'], recipients


def _sendgrid_error(kind: str) -> OSError:
    if kind not in SENDGRID_ERROR_KINDS:
        message = f'no SendGrid error is named {kind!r}'
        raise ValueError(message)

    if kind == 'refused':
        body = io.BytesIO(b'{"errors": [{"message": "The provided authorization is invalid"}]}')
        return urllib.error.HTTPError(SENDGRID_URL, 401, 'Unauthorized', HTTPMessage(), body)

    if kind == 'timed_out':
        return TimeoutError('timed out')

    reason = ConnectionRefusedError(111, 'Connection refused')
    return urllib.error.URLError(reason)


def _sign_in_finish(client: Client, *, code: str, email: str) -> _MonkeyPatchedWSGIResponse:
    assert code.isprintable()
    assert email.isprintable()

    body = {'code': code, 'email': email}
    return api_post(client, ACCOUNT_SIGN_IN_FINISH_PATH, body=body)


def _sign_in_start(client: Client, email: str) -> _MonkeyPatchedWSGIResponse:
    assert email.isprintable()

    body = {'email': email}
    return api_post(client, ACCOUNT_SIGN_IN_PATH, body=body)


def test_a_change_mails_a_code_to_the_new_address_and_moves_the_account_once_it_is_entered(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token = account_create(client)
    started = _change(client, token, email='  Morgan@Example.com ')
    code = _code_sent(sendgrid_fake)
    sent = _parts(sendgrid_fake, 0)
    click_tracking = {'enable': False, 'enable_text': False}
    tracking = {'click_tracking': click_tracking, 'open_tracking': {'enable': False}}

    assert started.status_code == 204
    assert _personalization(sendgrid_fake, 0) == (CHANGE_SUBJECT, ['Morgan@Example.com'])
    assert sendgrid_fake.requests[0].payload['tracking_settings'] == tracking
    assert list(sent) == ['text/plain', 'text/html']
    assert code in sent['text/html']
    assert 'within 15 minutes to make this the email for your account' in sent['text/plain']
    assert Account.objects.get().email == 'avery@example.com'

    finished = _change_finish(client, token, code=f' {code.lower()} ', email='morgan@example.com')
    notice = _parts(sendgrid_fake, 1)

    assert finished.status_code == 200
    assert finished.json() == account_get(client, token)
    assert finished.json()['email'] == 'Morgan@Example.com'
    assert _personalization(sendgrid_fake, 1) == (CHANGED_SUBJECT, ['avery@example.com'])
    assert 'now go to the new address' in notice['text/plain']
    assert 'mailto:info@stratusadv.com' in notice['text/html']
    assert all('morgan' not in part.casefold() for part in notice.values())
    assert CODE_PATTERN.search(notice['text/plain']) is None
    assert sendgrid_fake.requests[1].payload['tracking_settings'] == tracking
    assert not AccountEmailChange.objects.exists()
    assert len(sendgrid_fake.requests) == 2

    unknown = _sign_in_start(client, 'avery@example.com')
    moved = _sign_in_start(client, 'MORGAN@example.com')

    assert _error(unknown) == (400, 'request_invalid', UNKNOWN_MESSAGE)
    assert moved.status_code == 204
    assert _personalization(sendgrid_fake, 2)[1] == ['Morgan@Example.com']


def test_a_change_refuses_the_current_address_and_one_another_account_uses(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token = account_create(client)
    account_create(client, email='morgan@example.com')

    current = _change(client, token, email='AVERY@example.com')
    taken = _change(client, token, email=' MORGAN@example.com')

    assert _error(current) == (400, 'request_invalid', EMAIL_CURRENT_MESSAGE)
    assert _error(taken) == (400, 'request_invalid', TAKEN_MESSAGE)
    assert sendgrid_fake.requests == []
    assert not AccountEmailChange.objects.exists()


def test_a_code_for_an_address_taken_since_it_was_sent_changes_nothing(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token = account_create(client)
    started = _change(client, token, email='riley@example.com')
    code = _code_sent(sendgrid_fake)

    account_create(client, email='Riley@example.com')

    finished = _change_finish(client, token, code=code, email='riley@example.com')
    avery = Account.objects.get(email='avery@example.com')

    assert started.status_code == 204
    assert _error(finished) == (400, 'request_invalid', TAKEN_MESSAGE)
    assert avery.email_changes.count() == 1
    assert len(sendgrid_fake.requests) == 1


def test_a_change_code_works_only_for_its_account_and_the_address_it_went_to(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token_avery = account_create(client)
    token_morgan = account_create(client, email='morgan@example.com')
    started = _change(client, token_avery, email='riley@example.com')
    code = _code_sent(sendgrid_fake)
    crossed = _change_finish(client, token_morgan, code=code, email='riley@example.com')
    elsewhere = _change_finish(client, token_avery, code=code, email='quinn@example.com')

    assert started.status_code == 204
    assert _error(crossed) == (400, 'request_invalid', INVALID_MESSAGE)
    assert _error(elsewhere) == (400, 'request_invalid', INVALID_MESSAGE)
    assert account_get(client, token_morgan)['email'] == 'morgan@example.com'

    finished = _change_finish(client, token_avery, code=code, email='Riley@Example.com')

    assert finished.status_code == 200
    assert finished.json()['email'] == 'riley@example.com'


def test_a_change_code_never_signs_in_and_a_sign_in_code_never_changes_the_email(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token = account_create(client)
    started_change = _change(client, token, email='riley@example.com')
    code_change = _code_sent(sendgrid_fake)
    started_sign_in = _sign_in_start(client, 'avery@example.com')
    code_sign_in = _code_sent(sendgrid_fake)

    assert started_change.status_code == 204
    assert started_sign_in.status_code == 204

    signed_in_new = _sign_in_finish(client, code=code_change, email='riley@example.com')
    signed_in_old = _sign_in_finish(client, code=code_change, email='avery@example.com')
    changed_new = _change_finish(client, token, code=code_sign_in, email='riley@example.com')
    changed_old = _change_finish(client, token, code=code_sign_in, email='avery@example.com')

    assert _error(signed_in_new) == (400, 'request_invalid', INVALID_MESSAGE)
    assert _error(signed_in_old) == (400, 'request_invalid', INVALID_MESSAGE)
    assert _error(changed_new) == (400, 'request_invalid', INVALID_MESSAGE)
    assert _error(changed_old) == (400, 'request_invalid', INVALID_MESSAGE)
    assert Account.objects.get().email == 'avery@example.com'
    assert Account.objects.get().tokens.count() == 1


def test_a_change_retires_every_code_mailed_before_it(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token = account_create(client)
    started_sign_in = _sign_in_start(client, 'avery@example.com')
    code_sign_in = _code_sent(sendgrid_fake)
    started_first = _change(client, token, email='riley@example.com')
    code_first = _code_sent(sendgrid_fake)
    started_second = _change(client, token, email='quinn@example.com')
    code_second = _code_sent(sendgrid_fake)

    assert started_sign_in.status_code == 204
    assert started_first.status_code == 204
    assert started_second.status_code == 204

    finished = _change_finish(client, token, code=code_first, email='riley@example.com')
    second = _change_finish(client, token, code=code_second, email='quinn@example.com')
    signed_in_new = _sign_in_finish(client, code=code_sign_in, email='riley@example.com')
    signed_in_old = _sign_in_finish(client, code=code_sign_in, email='avery@example.com')

    assert finished.status_code == 200
    assert _error(second) == (400, 'request_invalid', INVALID_MESSAGE)
    assert _error(signed_in_new) == (400, 'request_invalid', INVALID_MESSAGE)
    assert _error(signed_in_old) == (400, 'request_invalid', INVALID_MESSAGE)
    assert Account.objects.get().email == 'riley@example.com'
    assert not AccountEmailChange.objects.exists()
    assert not AccountOneTimeCode.objects.exists()


def test_a_change_code_works_for_fifteen_minutes_and_expires_one_second_later(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    with time_machine.travel(START, tick=False) as traveller:
        token = account_create(client)
        started_lapsed = _change(client, token, email='riley@example.com')
        code_lapsed = _code_sent(sendgrid_fake)

        traveller.shift(timedelta(seconds=901))

        lapsed = _change_finish(client, token, code=code_lapsed, email='riley@example.com')
        started_kept = _change(client, token, email='riley@example.com')
        code_kept = _code_sent(sendgrid_fake)

        traveller.shift(timedelta(seconds=900))

        kept = _change_finish(client, token, code=code_kept, email='riley@example.com')

    assert started_lapsed.status_code == 204
    assert _error(lapsed) == (400, 'request_invalid', EXPIRED_MESSAGE)
    assert started_kept.status_code == 204
    assert kept.status_code == 200
    assert Account.objects.get().email == 'riley@example.com'


def test_change_codes_stop_at_five_an_hour_apart_from_sign_in_codes(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    with time_machine.travel(START, tick=False) as traveller:
        token = account_create(client)

        sent = [_change(client, token, email='riley@example.com').status_code for _ in range(5)]
        capped = _change(client, token, email='quinn@example.com')
        sign_in = _sign_in_start(client, 'avery@example.com')

        traveller.shift(timedelta(seconds=3600))

        held = _change(client, token, email='riley@example.com')

        traveller.shift(timedelta(seconds=1))

        reopened = _change(client, token, email='riley@example.com')

    assert sent == [204] * 5
    assert _error(capped) == (429, 'one_time_code_limit', LIMIT_MESSAGE)
    assert sign_in.status_code == 204
    assert _error(held) == (429, 'one_time_code_limit', LIMIT_MESSAGE)
    assert reopened.status_code == 204
    assert AccountEmailChange.objects.count() == 1
    assert len(sendgrid_fake.requests) == 7


@pytest.mark.parametrize('kind', SENDGRID_ERROR_KINDS)
def test_a_failed_code_email_answers_unavailable_and_its_code_still_works_if_it_arrives(
    client: Client,
    kind: str,
    sendgrid_fake: SendgridFake,
) -> None:
    assert kind in SENDGRID_ERROR_KINDS

    token = account_create(client)

    sendgrid_fake.error = _sendgrid_error(kind)
    response = _change(client, token, email='riley@example.com')
    code = _code_sent(sendgrid_fake)
    sendgrid_fake.error = None

    assert _error(response) == (503, 'email_unavailable', EMAIL_FAILED_MESSAGE)
    assert AccountEmailChange.objects.count() == 1

    finished = _change_finish(client, token, code=code, email='riley@example.com')

    assert finished.status_code == 200


def test_a_change_from_a_stored_address_that_cannot_get_mail_skips_the_notice(
    caplog: pytest.LogCaptureFixture,
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token = account_create(client)
    account = Account.objects.get()
    _ = account.services.save_model_obj(email='avery.example.com')

    assert '@' not in Account.objects.get().email

    started = _change(client, token, email='riley@example.com')

    with caplog.at_level(logging.WARNING, logger='app.account.services.email_service'):
        code = _code_sent(sendgrid_fake)
        finished = _change_finish(client, token, code=code, email='riley@example.com')

    assert started.status_code == 204
    assert finished.status_code == 200
    assert finished.json()['email'] == 'riley@example.com'
    assert Account.objects.get().email == 'riley@example.com'
    assert len(sendgrid_fake.requests) == 1
    assert _personalization(sendgrid_fake, 0) == (CHANGE_SUBJECT, ['riley@example.com'])
    assert f'Account {account.pk} had no address for the email changed notice' in caplog.text
    assert not AccountEmailChange.objects.exists()


@pytest.mark.parametrize('kind', SENDGRID_ERROR_KINDS)
def test_a_failed_notice_to_the_old_address_still_changes_the_email(
    caplog: pytest.LogCaptureFixture,
    client: Client,
    kind: str,
    sendgrid_fake: SendgridFake,
) -> None:
    assert kind in SENDGRID_ERROR_KINDS

    token = account_create(client)
    started = _change(client, token, email='riley@example.com')
    sendgrid_fake.error = _sendgrid_error(kind)

    with caplog.at_level(logging.ERROR, logger='app.account.sign_in.mail'):
        code = _code_sent(sendgrid_fake)
        finished = _change_finish(client, token, code=code, email='riley@example.com')

    assert started.status_code == 204
    assert finished.status_code == 200
    assert finished.json()['email'] == 'riley@example.com'
    assert _personalization(sendgrid_fake, 1) == (CHANGED_SUBJECT, ['avery@example.com'])
    assert 'SendGrid did not confirm the email changed notice' in caplog.text
    assert not AccountEmailChange.objects.exists()


def test_a_server_without_email_refuses_a_change_before_making_a_code(
    client: Client,
    settings: Settings,
) -> None:
    token = account_create(client)

    settings.SENDGRID_API_KEY = ''
    response = _change(client, token, email='riley@example.com')

    assert _error(response) == (503, 'email_unavailable', 'The server is not set up to send email.')
    assert not AccountEmailChange.objects.exists()


def test_a_change_refuses_malformed_codes_and_emails_with_the_reason(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token = account_create(client)
    started = _change(client, token, email='riley@example.com')
    code = _code_sent(sendgrid_fake)
    email_overlong = 'a' * 243 + '@example.com'
    email_length_message = 'Enter an email address of at most 254 characters.'

    start_cases = [
        ('riley@', 'Enter a valid email address.'),
        ('   ', 'Enter a valid email address.'),
        (email_overlong, email_length_message),
    ]

    finish_cases = [
        ('X' * 65, 'riley@example.com', INVALID_MESSAGE),
        ('UUUU-UUUU-UUUU', 'riley@example.com', INVALID_MESSAGE),
        (code[:-1], 'riley@example.com', INVALID_MESSAGE),
        ('ZZZZ-ZZZZ-ZZZZ', 'riley@example.com', INVALID_MESSAGE),
        (code, 'riley@', 'Enter a valid email address.'),
        (code, email_overlong, email_length_message),
    ]

    assert started.status_code == 204
    assert len(email_overlong) == 255

    for email, message in start_cases:
        response = _change(client, token, email=email)

        assert _error(response) == (400, 'request_invalid', message), email

    for typed, email, message in finish_cases:
        response = _change_finish(client, token, code=typed, email=email)

        assert _error(response) == (400, 'request_invalid', message), typed

    finished = _change_finish(client, token, code=code, email='riley@example.com')

    assert finished.status_code == 200
    assert len(sendgrid_fake.requests) == 2


def test_a_change_needs_a_signed_in_computer(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    account_create(client)

    started = _change(client, '', email='riley@example.com')
    finished = _change_finish(client, 'garbage-token', code='ZZZZ-ZZZZ-ZZZZ', email='r@x.ca')

    assert started.status_code == 401
    assert finished.status_code == 401
    assert sendgrid_fake.requests == []
    assert Account.objects.get().email == 'avery@example.com'
