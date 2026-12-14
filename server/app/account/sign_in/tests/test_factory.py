from __future__ import annotations

import hashlib

import pytest

from functools import partialmethod
from typing_extensions import TYPE_CHECKING

from django.db import transaction

from app.account.models import Account
from app.account.sign_in.models import AccountEmailChange, AccountOneTimeCode, AccountToken
from app.account.sign_in.services.factory_service import (
    AccountEmailChangeFactoryService,
    AccountOneTimeCodeFactoryService,
    AccountTokenFactoryService,
)
from app.account.tests.factories import create_test_account

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.db.models import Model


CODE = 'ABCDEFGHJKMN'
EMAIL_NEW = 'morgan@example.com'
TOKEN = 'remi-token'

FACTORY_CLASSES = (
    AccountEmailChangeFactoryService,
    AccountOneTimeCodeFactoryService,
    AccountTokenFactoryService,
)


def _save_reported_as_update(
    service: (
        AccountEmailChangeFactoryService
        | AccountOneTimeCodeFactoryService
        | AccountTokenFactoryService
    ),
    *,
    save: Callable[..., tuple[Model, bool]],
) -> tuple[Model, bool]:
    assert service.model_obj_is_new

    saved, _ = save(service)

    assert saved.pk is not None

    return saved, False


@pytest.mark.django_db
def test_email_change_factory_stores_the_stripped_address_and_one_digest_for_a_saved_account(
) -> None:
    account = create_test_account()
    unsaved = Account(email='riley@example.com', name='Riley', region='CA-AB')
    email_overlong = 'a' * 243 + '@example.com'

    assert unsaved.pk is None

    with pytest.raises(ValueError, match='account must be saved'):
        AccountEmailChange.services.factory.create(account=unsaved, code=CODE, email=EMAIL_NEW)

    with pytest.raises(ValueError, match='an email change stores only a valid code'):
        AccountEmailChange.services.factory.create(
            account=account,
            code='ABCD-EFGH-JKMN',
            email=EMAIL_NEW,
        )

    with pytest.raises(ValueError, match='email must be 1 to 254 characters: 0'):
        AccountEmailChange.services.factory.create(account=account, code=CODE, email='')

    with pytest.raises(ValueError, match='email must be 1 to 254 characters: 255'):
        AccountEmailChange.services.factory.create(account=account, code=CODE, email=email_overlong)

    with pytest.raises(ValueError, match='stores its address stripped'):
        AccountEmailChange.services.factory.create(account=account, code=CODE, email=' morgan@x.ca')

    created = AccountEmailChange.services.factory.create(
        account=account,
        code=CODE,
        email=EMAIL_NEW,
    )

    with pytest.raises(RuntimeError, match='an email change factory creates one change'):
        created.services.factory.create(account=account, code=CODE, email=EMAIL_NEW)

    stored = AccountEmailChange.objects.get()

    assert len(email_overlong) == 255
    assert stored.pk == created.pk
    assert stored.account_id == account.pk
    assert stored.code_hash == hashlib.sha256(CODE.encode()).hexdigest()
    assert stored.email == EMAIL_NEW


@pytest.mark.django_db
def test_one_time_code_factory_stores_one_digest_for_a_saved_account_and_a_valid_code() -> None:
    account = create_test_account()
    unsaved = Account(email='morgan@example.com', name='Morgan', region='CA-AB')

    assert unsaved.pk is None

    with pytest.raises(ValueError, match='account must be saved'):
        AccountOneTimeCode.services.factory.create(account=unsaved, code=CODE)

    with pytest.raises(ValueError, match='a one-time code is stored only once valid'):
        AccountOneTimeCode.services.factory.create(account=account, code='ABCD-EFGH-JKMN')

    created = AccountOneTimeCode.services.factory.create(account=account, code=CODE)

    with pytest.raises(RuntimeError, match='a one-time code factory creates one code'):
        created.services.factory.create(account=account, code=CODE)

    stored = AccountOneTimeCode.objects.get()

    assert stored.pk == created.pk
    assert stored.code_hash == hashlib.sha256(CODE.encode()).hexdigest()


@pytest.mark.django_db
def test_token_factory_stores_the_digest_once_for_a_saved_account() -> None:
    account = create_test_account()
    unsaved = Account(email='morgan@example.com', name='Morgan', region='CA-AB')

    assert unsaved.pk is None

    with pytest.raises(ValueError, match='account must be saved'):
        AccountToken.services.factory.create(account=unsaved, token=TOKEN)

    with pytest.raises(ValueError, match='token must be 1 to 256 characters: 0'):
        AccountToken.services.factory.create(account=account, token='')

    with pytest.raises(ValueError, match='token must be 1 to 256 characters: 257'):
        AccountToken.services.factory.create(account=account, token='a' * 257)

    created = AccountToken.services.factory.create(account=account, token=TOKEN)

    with pytest.raises(RuntimeError, match='a token factory creates one token'):
        created.services.factory.create(account=account, token=TOKEN)

    assert account.tokens.filter(pk=created.pk).get().token_hash == (
        hashlib.sha256(TOKEN.encode()).hexdigest()
    )


@pytest.mark.django_db
def test_sign_in_rows_saved_as_updates_are_refused_and_rolled_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    account = create_test_account()
    tokens_before = account.tokens.count()

    for factory_class in FACTORY_CLASSES:
        save_reported_as_update = partialmethod(
            _save_reported_as_update,
            save=factory_class.save_model_obj,
        )

        monkeypatch.setattr(factory_class, 'save_model_obj', save_reported_as_update)

    with pytest.raises(RuntimeError, match='was updated instead of created'), transaction.atomic():
        AccountOneTimeCode.services.factory.create(account=account, code=CODE)

    with pytest.raises(RuntimeError, match='was updated instead of created'), transaction.atomic():
        AccountToken.services.factory.create(account=account, token=TOKEN)

    with pytest.raises(RuntimeError, match='was updated instead of created'), transaction.atomic():
        AccountEmailChange.services.factory.create(account=account, code=CODE, email=EMAIL_NEW)

    assert not account.email_changes.exists()
    assert not account.one_time_codes.exists()
    assert account.tokens.count() == tokens_before


@pytest.mark.django_db(transaction=True)
def test_sign_in_rows_written_outside_a_transaction_are_a_programming_error() -> None:
    account = create_test_account()

    assert not transaction.get_connection().in_atomic_block

    with pytest.raises(RuntimeError, match='inside the transaction that locked its account'):
        AccountOneTimeCode.services.factory.create(account=account, code=CODE)

    with pytest.raises(RuntimeError, match='inside the transaction that holds its account'):
        AccountToken.services.factory.create(account=account, token=TOKEN)

    with pytest.raises(RuntimeError, match='locked by its email only inside a transaction'):
        Account.services.sign_in._account_locked_by_email('avery@example.com')

    with pytest.raises(RuntimeError, match='inside the transaction that locked its account'):
        AccountEmailChange.services.factory.create(account=account, code=CODE, email=EMAIL_NEW)

    with pytest.raises(RuntimeError, match='an account is locked inside the transaction'):
        account.services.email._account_locked()

    assert not account.email_changes.exists()
    assert not account.one_time_codes.exists()
    assert account.tokens.count() == 1
