from __future__ import annotations

from typing_extensions import TYPE_CHECKING, Self

from django.db.models import QuerySet

from app.account.constants import ACCOUNT_EMAIL_LENGTH_MAX, ACCOUNT_TOKEN_HASH_LENGTH

if TYPE_CHECKING:
    from datetime import datetime

    from app.account.sign_in.models import AccountEmailChange, AccountOneTimeCode


class AccountEmailChangeQuerySet(QuerySet['AccountEmailChange']):
    def before(self, moment: datetime) -> Self:
        if moment.tzinfo is None:
            message = f'moment must carry a time zone: {moment!r}'
            raise ValueError(message)

        return self.filter(created_datetime__lt=moment)

    def by_code_hash(self, code_hash: str) -> Self:
        if len(code_hash) != ACCOUNT_TOKEN_HASH_LENGTH:
            message = (
                f'code_hash must be {ACCOUNT_TOKEN_HASH_LENGTH} characters, '
                f'not {len(code_hash)}'
            )

            raise ValueError(message)

        return self.filter(code_hash=code_hash)

    def by_email(self, email: str) -> Self:
        if not 0 < len(email) <= ACCOUNT_EMAIL_LENGTH_MAX:
            message = f'email must be 1 to {ACCOUNT_EMAIL_LENGTH_MAX} characters: {len(email)}'
            raise ValueError(message)

        return self.filter(email__iexact=email)

    def since(self, moment: datetime) -> Self:
        if moment.tzinfo is None:
            message = f'moment must carry a time zone: {moment!r}'
            raise ValueError(message)

        return self.filter(created_datetime__gte=moment)


class AccountOneTimeCodeQuerySet(QuerySet['AccountOneTimeCode']):
    def before(self, moment: datetime) -> Self:
        if moment.tzinfo is None:
            message = f'moment must carry a time zone: {moment!r}'
            raise ValueError(message)

        return self.filter(created_datetime__lt=moment)

    def by_code_hash(self, code_hash: str) -> Self:
        if len(code_hash) != ACCOUNT_TOKEN_HASH_LENGTH:
            message = (
                f'code_hash must be {ACCOUNT_TOKEN_HASH_LENGTH} characters, '
                f'not {len(code_hash)}'
            )

            raise ValueError(message)

        return self.filter(code_hash=code_hash)

    def since(self, moment: datetime) -> Self:
        if moment.tzinfo is None:
            message = f'moment must carry a time zone: {moment!r}'
            raise ValueError(message)

        return self.filter(created_datetime__gte=moment)
