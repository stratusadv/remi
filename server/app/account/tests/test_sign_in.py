from __future__ import annotations

import io
import re
import urllib.error

import pytest
import time_machine

from datetime import UTC, datetime, timedelta
from http.client import HTTPMessage
from typing_extensions import TYPE_CHECKING

from app.account.models import Account
from app.account.sign_in.models import AccountOneTimeCode
from app.account.tests.factories import create_test_account
from harness.api import (
    ACCOUNT_PATH,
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
CODE_PATTERN = re.compile(r'[0-9A-HJKMNP-TV-Z]{4}(?:-[0-9A-HJKMNP-TV-Z]{4}){2}')
EMAIL_FAILED_MESSAGE = 'The email did not send. Try again in a minute.'
EXPIRED_MESSAGE = 'That one-time code expired. Email yourself a new one.'
INVALID_MESSAGE = 'That one-time code is not valid.'
LIMIT_MESSAGE = '5 one-time codes were requested for this email in the last hour. Try again later.'
SENDGRID_ERROR_KINDS = ('refused', 'timed_out', 'unreachable')
START = datetime(2026, 11, 19, 19, 0, tzinfo=UTC)
UNKNOWN_MESSAGE = 'No remi account uses this email.'


def _code_sent(sendgrid_fake: SendgridFake) -> str:
    assert sendgrid_fake.requests

    content = sendgrid_fake.requests[-1].payload['content']

    assert isinstance(content, list)

    parts = [part['value'] for part in content if part['type'] == 'text/plain']
    found = CODE_PATTERN.findall(parts[0])

    if len(found) != 1:
        message = f'the email carries {len(found)} one-time codes'
        raise AssertionError(message)

    return found[0]


def _error(response: _MonkeyPatchedWSGIResponse) -> tuple[int, str, str]:
    assert response.status_code >= 400

    error = response.json()['error']
    return response.status_code, error['code'], error['message']


def _finish(client: Client, *, code: str, email: str) -> _MonkeyPatchedWSGIResponse:
    assert code.isprintable()
    assert email.isprintable()

    body = {'code': code, 'email': email}
    return api_post(client, ACCOUNT_SIGN_IN_FINISH_PATH, body=body)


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


def _start(client: Client, email: str) -> _MonkeyPatchedWSGIResponse:
    assert email.isprintable()

    body = {'email': email}
    return api_post(client, ACCOUNT_SIGN_IN_PATH, body=body)


def _status_with(client: Client, token: str) -> int:
    assert token.isprintable()

    headers = {'Authorization': f'Bearer {token}'}
    return client.get(ACCOUNT_PATH, headers=headers).status_code


def test_an_emailed_code_signs_in_another_computer_once_and_the_first_stays_signed_in(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token_first = account_create(client)
    started = _start(client, '  AVERY@Example.com ')
    code = _code_sent(sendgrid_fake)
    payload = sendgrid_fake.requests[0].payload
    recipient = {'email': 'avery@example.com'}
    personalization = {'subject': 'Your remi one-time code', 'to': [recipient]}
    parts = [part['value'] for part in payload['content']]
    click_tracking = {'enable': False, 'enable_text': False}
    tracking = {'click_tracking': click_tracking, 'open_tracking': {'enable': False}}

    assert _status_with(client, token_first) == 200
    assert started.status_code == 204
    assert code in parts[1]
    assert payload['personalizations'] == [personalization]
    assert payload['tracking_settings'] == tracking
    assert 'within 15 minutes' in parts[0]
    assert [part['type'] for part in payload['content']] == ['text/plain', 'text/html']
    assert len(sendgrid_fake.requests) == 1

    finished = _finish(client, code=f' {code.lower()} ', email='avery@example.com')
    token_second = finished.json()['token']
    account_first = account_get(client, token_first)

    assert finished.status_code == 200
    assert token_second != token_first
    assert finished.json()['account'] == account_first
    assert account_get(client, token_second) == account_first
    assert Account.objects.get().tokens.count() == 2
    assert not AccountOneTimeCode.objects.exists()

    reused = _finish(client, code=code, email='avery@example.com')

    assert _error(reused) == (400, 'request_invalid', INVALID_MESSAGE)
    assert Account.objects.get().tokens.count() == 2


def test_no_code_is_made_or_sent_for_an_email_without_an_account(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    account_create(client)

    response = _start(client, 'morgan@example.com')

    assert _error(response) == (400, 'request_invalid', UNKNOWN_MESSAGE)
    assert sendgrid_fake.requests == []
    assert not AccountOneTimeCode.objects.exists()


def test_a_code_works_for_fifteen_minutes_and_expires_one_second_later(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    with time_machine.travel(START, tick=False) as traveller:
        account_create(client)

        started_kept = _start(client, 'avery@example.com')
        code_kept = _code_sent(sendgrid_fake)

        traveller.shift(timedelta(seconds=900))

        kept = _finish(client, code=code_kept, email='avery@example.com')
        started_lapsed = _start(client, 'avery@example.com')
        code_lapsed = _code_sent(sendgrid_fake)

        traveller.shift(timedelta(seconds=901))

        lapsed = _finish(client, code=code_lapsed, email='avery@example.com')

    assert started_kept.status_code == 204
    assert kept.status_code == 200
    assert started_lapsed.status_code == 204
    assert _error(lapsed) == (400, 'request_invalid', EXPIRED_MESSAGE)
    assert AccountOneTimeCode.objects.count() == 1


def test_codes_stop_at_five_an_hour_for_an_account_and_start_again_after_it(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    with time_machine.travel(START, tick=False) as traveller:
        account_create(client)

        sent = [_start(client, 'avery@example.com').status_code for _ in range(5)]
        capped = _start(client, 'Avery@Example.com')

        traveller.shift(timedelta(seconds=3600))

        held = _start(client, 'avery@example.com')

        traveller.shift(timedelta(seconds=1))

        reopened = _start(client, 'avery@example.com')

    assert sent == [204] * 5
    assert _error(capped) == (429, 'one_time_code_limit', LIMIT_MESSAGE)
    assert _error(held) == (429, 'one_time_code_limit', LIMIT_MESSAGE)
    assert reopened.status_code == 204
    assert len(sendgrid_fake.requests) == 6


def test_a_code_sent_after_the_hour_deletes_the_codes_that_left_it_and_keeps_the_rest(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    with time_machine.travel(START, tick=False) as traveller:
        account_create(client)

        started_first = _start(client, 'avery@example.com')
        started_second = _start(client, 'avery@example.com')

        traveller.shift(timedelta(seconds=1800))

        started_third = _start(client, 'avery@example.com')

        traveller.shift(timedelta(seconds=1801))

        started_fourth = _start(client, 'avery@example.com')

    created = sorted(AccountOneTimeCode.objects.values_list('created_datetime', flat=True))
    kept = [START + timedelta(seconds=1800), START + timedelta(seconds=3601)]

    assert started_first.status_code == 204
    assert started_second.status_code == 204
    assert started_third.status_code == 204
    assert started_fourth.status_code == 204
    assert created == kept
    assert len(sendgrid_fake.requests) == 4


def test_a_code_signs_in_only_the_account_it_was_sent_to(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    account_create(client, email='avery@example.com')
    account_create(client, email='morgan@example.com')

    started = _start(client, 'avery@example.com')
    code = _code_sent(sendgrid_fake)
    crossed = _finish(client, code=code, email='morgan@example.com')
    unknown = _finish(client, code=code, email='riley@example.com')
    morgan = Account.objects.get(email='morgan@example.com')

    assert started.status_code == 204
    assert _error(crossed) == (400, 'request_invalid', INVALID_MESSAGE)
    assert _error(unknown) == (400, 'request_invalid', INVALID_MESSAGE)
    assert morgan.tokens.count() == 1

    finished = _finish(client, code=code, email='avery@example.com')

    assert finished.status_code == 200
    assert finished.json()['account']['email'] == 'avery@example.com'


@pytest.mark.parametrize('kind', SENDGRID_ERROR_KINDS)
def test_a_failed_email_answers_unavailable_and_its_code_still_works_if_it_arrives(
    client: Client,
    kind: str,
    sendgrid_fake: SendgridFake,
) -> None:
    assert kind in SENDGRID_ERROR_KINDS

    account_create(client)

    sendgrid_fake.error = _sendgrid_error(kind)
    response = _start(client, 'avery@example.com')
    code = _code_sent(sendgrid_fake)
    sendgrid_fake.error = None

    assert _error(response) == (503, 'email_unavailable', EMAIL_FAILED_MESSAGE)
    assert AccountOneTimeCode.objects.count() == 1

    finished = _finish(client, code=code, email='avery@example.com')

    assert finished.status_code == 200


def test_a_server_without_email_refuses_before_making_a_code(
    client: Client,
    settings: Settings,
) -> None:
    account_create(client)

    settings.SENDGRID_API_KEY = ''
    response = _start(client, 'avery@example.com')

    assert _error(response) == (503, 'email_unavailable', 'The server is not set up to send email.')
    assert not AccountOneTimeCode.objects.exists()


def test_a_reissued_sign_in_code_signs_out_every_computer(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    token_first = account_create(client)
    started = _start(client, 'avery@example.com')
    finished = _finish(client, code=_code_sent(sendgrid_fake), email='avery@example.com')
    token_second = finished.json()['token']
    token_third = Account.objects.get().services.processor.token_issue()

    assert started.status_code == 204
    assert finished.status_code == 200
    assert _status_with(client, token_first) == 401
    assert _status_with(client, token_second) == 401
    assert _status_with(client, token_third) == 200
    assert Account.objects.get().tokens.count() == 1


def test_sign_in_refuses_malformed_codes_and_emails_with_the_reason(
    client: Client,
    sendgrid_fake: SendgridFake,
) -> None:
    account_create(client)

    started = _start(client, 'avery@example.com')
    code = _code_sent(sendgrid_fake)
    email_overlong = 'a' * 243 + '@example.com'
    email_length_message = 'Enter an email address of at most 254 characters.'

    start_cases = [
        ('avery@', 'Enter a valid email address.'),
        (email_overlong, email_length_message),
    ]

    finish_cases = [
        ('X' * 65, 'avery@example.com', INVALID_MESSAGE),
        ('UUUU-UUUU-UUUU', 'avery@example.com', INVALID_MESSAGE),
        (code[:-1], 'avery@example.com', INVALID_MESSAGE),
        ('ZZZZ-ZZZZ-ZZZZ', 'avery@example.com', INVALID_MESSAGE),
        (code, 'avery@', 'Enter a valid email address.'),
    ]

    assert started.status_code == 204
    assert len(email_overlong) == 255

    for email, message in start_cases:
        response = _start(client, email)

        assert _error(response) == (400, 'request_invalid', message), email

    for typed, email, message in finish_cases:
        response = _finish(client, code=typed, email=email)

        assert _error(response) == (400, 'request_invalid', message), typed

    finished = _finish(client, code=code, email='avery@example.com')

    assert finished.status_code == 200
    assert len(sendgrid_fake.requests) == 1


def test_sign_in_from_a_saved_account_is_a_programming_error() -> None:
    account = create_test_account()

    with pytest.raises(RuntimeError, match='a sign-in finds its account by email'):
        account.services.sign_in.code_send(email='avery@example.com')

    with pytest.raises(RuntimeError, match='a sign-in finds its account by email'):
        account.services.sign_in.code_finish(code='ZZZZ-ZZZZ-ZZZZ', email='avery@example.com')

    assert not AccountOneTimeCode.objects.exists()
