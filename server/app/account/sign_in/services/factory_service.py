from __future__ import annotations

from typing_extensions import TYPE_CHECKING

from django.db import transaction

from django_spire.contrib.constructor.service import BaseDjangoModelService

from app.account.constants import ACCOUNT_EMAIL_LENGTH_MAX, ACCOUNT_TOKEN_LENGTH_MAX
from app.account.tokens import one_time_code_is_valid, token_hash

if TYPE_CHECKING:
    from app.account.models import Account
    from app.account.sign_in.models import AccountEmailChange, AccountOneTimeCode, AccountToken


class AccountEmailChangeFactoryService(BaseDjangoModelService['AccountEmailChange']):
    obj: AccountEmailChange

    def create(self, *, account: Account, code: str, email: str) -> AccountEmailChange:
        if account.pk is None:
            message = f'account must be saved: {account!r}'
            raise ValueError(message)

        if not one_time_code_is_valid(code):
            message = f'an email change stores only a valid code, not one of {len(code)} characters'
            raise ValueError(message)

        if not 0 < len(email) <= ACCOUNT_EMAIL_LENGTH_MAX:
            message = f'email must be 1 to {ACCOUNT_EMAIL_LENGTH_MAX} characters: {len(email)}'
            raise ValueError(message)

        if email != email.strip():
            message = 'an email change stores its address stripped'
            raise ValueError(message)

        if not self.model_obj_is_new:
            message = f'an email change factory creates one change, and already holds {self.obj!r}'
            raise RuntimeError(message)

        if not transaction.get_connection().in_atomic_block:
            message = 'an email change is written inside the transaction that locked its account'
            raise RuntimeError(message)

        self.obj.account = account
        self.obj.code_hash = token_hash(code)
        self.obj.email = email

        _, created = self.save_model_obj()

        if not created:
            message = f'the email change {self.obj!r} was updated instead of created'
            raise RuntimeError(message)

        return self.obj


class AccountOneTimeCodeFactoryService(BaseDjangoModelService['AccountOneTimeCode']):
    obj: AccountOneTimeCode

    def create(self, *, account: Account, code: str) -> AccountOneTimeCode:
        if account.pk is None:
            message = f'account must be saved: {account!r}'
            raise ValueError(message)

        if not one_time_code_is_valid(code):
            message = f'a one-time code is stored only once valid, not at {len(code)} characters'
            raise ValueError(message)

        if not self.model_obj_is_new:
            message = f'a one-time code factory creates one code, and already holds {self.obj!r}'
            raise RuntimeError(message)

        if not transaction.get_connection().in_atomic_block:
            message = 'a one-time code is written inside the transaction that locked its account'
            raise RuntimeError(message)

        self.obj.account = account
        self.obj.code_hash = token_hash(code)

        _, created = self.save_model_obj()

        if not created:
            message = f'the one-time code {self.obj!r} was updated instead of created'
            raise RuntimeError(message)

        return self.obj


class AccountTokenFactoryService(BaseDjangoModelService['AccountToken']):
    obj: AccountToken

    def create(self, *, account: Account, token: str) -> AccountToken:
        if account.pk is None:
            message = f'account must be saved: {account!r}'
            raise ValueError(message)

        if not 0 < len(token) <= ACCOUNT_TOKEN_LENGTH_MAX:
            message = f'token must be 1 to {ACCOUNT_TOKEN_LENGTH_MAX} characters: {len(token)}'
            raise ValueError(message)

        if not self.model_obj_is_new:
            message = f'a token factory creates one token, and already holds {self.obj!r}'
            raise RuntimeError(message)

        if not transaction.get_connection().in_atomic_block:
            message = 'a token is written inside the transaction that holds its account'
            raise RuntimeError(message)

        self.obj.account = account
        self.obj.token_hash = token_hash(token)

        _, created = self.save_model_obj()

        if not created:
            message = f'the token {self.obj!r} was updated instead of created'
            raise RuntimeError(message)

        return self.obj
