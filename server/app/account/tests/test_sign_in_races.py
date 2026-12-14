from __future__ import annotations

import threading

import pytest

from functools import partial, partialmethod
from typing_extensions import TYPE_CHECKING

from django.db import connection, transaction

from app.account.models import Account
from app.account.sign_in.models import AccountEmailChange, AccountOneTimeCode, AccountToken
from app.account.sign_in.services.factory_service import AccountTokenFactoryService
from app.account.tests.factories import create_test_account
from app.account.tokens import one_time_code_format, one_time_code_generate
from app.core.exceptions import RequestInvalidError

if TYPE_CHECKING:
    from collections.abc import Callable


EMAIL_CHANGE_TAKEN_MESSAGE = 'Another account already uses this email.'
EMAIL_TAKEN_MESSAGE = 'An account already uses this email. Sign in with a one-time code sent to it.'
INVALID_MESSAGE = 'That one-time code is not valid.'
LOCK_HOLD_SECONDS = 1.0
THREAD_WAIT_SECONDS = 10.0


def _change_finish_thread(
    *,
    account: Account,
    code: str,
    done: threading.Event,
    outcomes: dict[str, str],
) -> None:
    name = threading.current_thread().name

    assert name not in outcomes
    assert account.pk is not None
    assert code.strip() != ''
    assert not done.is_set()

    try:
        changed = account.services.email.change_finish(code=code, email='riley@example.com')
    except RequestInvalidError as error:
        outcomes[name] = str(error)
    else:
        outcomes[name] = changed.email
    finally:
        done.set()
        connection.close()


def _finish_thread(
    *,
    code: str,
    done: threading.Event,
    outcomes: dict[str, str],
) -> None:
    name = threading.current_thread().name

    assert name not in outcomes
    assert code.strip() != ''
    assert not done.is_set()

    try:
        _, token = Account.services.sign_in.code_finish(code=code, email='avery@example.com')
    except RequestInvalidError as error:
        outcomes[name] = str(error)
    else:
        outcomes[name] = token
    finally:
        done.set()
        connection.close()


def _signup_thread(
    *,
    done: threading.Event,
    email: str,
    outcomes: dict[str, str],
) -> None:
    name = threading.current_thread().name

    assert name not in outcomes
    assert '@' in email
    assert not done.is_set()

    try:
        account, _ = Account.services.factory.create(
            email=email,
            name='Avery',
            promo_code='',
            region='CA-AB',
        )
    except RequestInvalidError as error:
        outcomes[name] = str(error)
    else:
        outcomes[name] = account.email
    finally:
        done.set()
        connection.close()


def _token_create_pausing(
    service: AccountTokenFactoryService,
    *,
    done_second: threading.Event,
    entered_first: threading.Event,
    token_create: Callable[..., AccountToken],
    **fields: object,
) -> AccountToken:
    name = threading.current_thread().name

    assert service.model_obj_is_new
    assert fields.keys() == {'account', 'token'}
    assert not done_second.is_set()
    assert entered_first.is_set() == (name == 'second')

    if name == 'first':
        entered_first.set()
        waited = done_second.wait(timeout=LOCK_HOLD_SECONDS)

        assert not waited

    return token_create(service, **fields)


def _race(
    monkeypatch: pytest.MonkeyPatch,
    *,
    first: Callable[..., None],
    second: Callable[..., None],
) -> None:
    entered_first = threading.Event()
    done_first = threading.Event()
    done_second = threading.Event()
    token_create_original = AccountTokenFactoryService.create

    token_create_pausing = partialmethod(
        _token_create_pausing,
        done_second=done_second,
        entered_first=entered_first,
        token_create=token_create_original,
    )

    monkeypatch.setattr(AccountTokenFactoryService, 'create', token_create_pausing)

    thread_first = threading.Thread(target=partial(first, done=done_first), name='first')
    thread_second = threading.Thread(target=partial(second, done=done_second), name='second')

    thread_first.start()

    entered = entered_first.wait(timeout=THREAD_WAIT_SECONDS)

    assert entered

    thread_second.start()
    thread_first.join(timeout=THREAD_WAIT_SECONDS)
    thread_second.join(timeout=THREAD_WAIT_SECONDS)
    monkeypatch.undo()

    assert done_first.is_set()
    assert done_second.is_set()


@pytest.mark.django_db(transaction=True)
def test_two_signups_racing_for_one_email_make_one_account_and_refuse_the_other(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    outcomes: dict[str, str] = {}
    first = partial(_signup_thread, email='avery@example.com', outcomes=outcomes)
    second = partial(_signup_thread, email='AVERY@example.com', outcomes=outcomes)

    _race(monkeypatch, first=first, second=second)

    assert outcomes == {'first': 'avery@example.com', 'second': EMAIL_TAKEN_MESSAGE}
    assert list(Account.objects.values_list('email', flat=True)) == ['avery@example.com']
    assert AccountToken.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_two_finishes_racing_with_one_code_sign_in_one_computer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    account = create_test_account()
    code = one_time_code_generate()

    with transaction.atomic():
        AccountOneTimeCode.services.factory.create(account=account, code=code)

    outcomes: dict[str, str] = {}
    first = partial(_finish_thread, code=one_time_code_format(code), outcomes=outcomes)
    second = partial(_finish_thread, code=code.lower(), outcomes=outcomes)

    _race(monkeypatch, first=first, second=second)

    assert outcomes['second'] == INVALID_MESSAGE
    assert outcomes['first'] != INVALID_MESSAGE
    assert account.tokens.count() == 2
    assert not account.one_time_codes.exists()


@pytest.mark.django_db(transaction=True)
def test_a_signup_and_an_email_change_racing_for_one_address_keep_the_signup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    account = create_test_account()
    code = one_time_code_generate()

    with transaction.atomic():
        AccountEmailChange.services.factory.create(
            account=account,
            code=code,
            email='riley@example.com',
        )

    outcomes: dict[str, str] = {}
    first = partial(_signup_thread, email='Riley@example.com', outcomes=outcomes)
    second = partial(_change_finish_thread, account=account, code=code, outcomes=outcomes)

    _race(monkeypatch, first=first, second=second)

    emails = sorted(Account.objects.values_list('email', flat=True))

    assert outcomes == {'first': 'Riley@example.com', 'second': EMAIL_CHANGE_TAKEN_MESSAGE}
    assert emails == ['Riley@example.com', 'avery@example.com']
    assert account.email_changes.count() == 1
