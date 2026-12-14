from __future__ import annotations

from datetime import timedelta
from typing_extensions import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from django_spire.contrib.constructor.service import BaseDjangoModelService

from app.account.constants import (
    ACCOUNT_EMAIL_LENGTH_MAX,
    ONE_TIME_CODE_HOUR_COUNT_MAX,
    ONE_TIME_CODE_INPUT_LENGTH_MAX,
    ONE_TIME_CODE_LIFETIME_SECONDS,
    SECONDS_PER_HOUR,
)
from app.account.services.factory_service import EMAIL_LENGTH_MESSAGE, account_email_validate
from app.account.sign_in.mail import one_time_code_email_send
from app.account.sign_in.models import AccountOneTimeCode, AccountToken
from app.account.tokens import (
    one_time_code_generate,
    one_time_code_is_valid,
    one_time_code_normalize,
    token_generate,
    token_hash,
)
from app.core.exceptions import EmailUnavailableError, OneTimeCodeLimitError, RequestInvalidError
from app.core.mail import MAIL_UNCONFIGURED_MESSAGE, mail_configured

if TYPE_CHECKING:
    from app.account.models import Account


ACCOUNT_EMAIL_UNKNOWN_MESSAGE = 'No remi account uses this email.'
ONE_TIME_CODE_EXPIRED_MESSAGE = 'That one-time code expired. Email yourself a new one.'
ONE_TIME_CODE_INVALID_MESSAGE = 'That one-time code is not valid.'

ONE_TIME_CODE_LIMIT_MESSAGE = (
    f'{ONE_TIME_CODE_HOUR_COUNT_MAX} one-time codes were requested for this email '
    'in the last hour. Try again later.'
)


class AccountSignInService(BaseDjangoModelService['Account']):
    obj: Account

    def _account_locked_by_email(self, email: str) -> Account | None:
        if not transaction.get_connection().in_atomic_block:
            message = 'an account is locked by its email only inside a transaction'
            raise RuntimeError(message)

        if email != email.strip():
            message = f'an account is found by its email once stripped: {email!r}'
            raise ValueError(message)

        return self.obj_class.objects.active().by_email(email).locked().first()

    def code_finish(self, *, code: str, email: str) -> tuple[Account, str]:
        if len(code) > ONE_TIME_CODE_INPUT_LENGTH_MAX:
            raise RequestInvalidError(ONE_TIME_CODE_INVALID_MESSAGE)

        if not one_time_code_is_valid(one_time_code_normalize(code)):
            raise RequestInvalidError(ONE_TIME_CODE_INVALID_MESSAGE)

        if len(email.strip()) > ACCOUNT_EMAIL_LENGTH_MAX:
            raise RequestInvalidError(EMAIL_LENGTH_MESSAGE)

        email_clean = email.strip()

        account_email_validate(email_clean)

        if not self.model_obj_is_new:
            message = f'a sign-in finds its account by email, and already holds {self.obj!r}'
            raise RuntimeError(message)

        token = token_generate()

        with transaction.atomic():
            account = self._account_locked_by_email(email_clean)

            if account is None:
                raise RequestInvalidError(ONE_TIME_CODE_INVALID_MESSAGE)

            code_hash = token_hash(one_time_code_normalize(code))
            one_time_code = account.one_time_codes.by_code_hash(code_hash).first()

            if one_time_code is None:
                raise RequestInvalidError(ONE_TIME_CODE_INVALID_MESSAGE)

            lifetime_start = timezone.now() - timedelta(seconds=ONE_TIME_CODE_LIFETIME_SECONDS)

            if one_time_code.created_datetime < lifetime_start:
                raise RequestInvalidError(ONE_TIME_CODE_EXPIRED_MESSAGE)

            account.one_time_codes.all().delete()
            AccountToken.services.factory.create(account=account, token=token)

        return account, token

    def code_send(self, *, email: str) -> None:
        if len(email.strip()) > ACCOUNT_EMAIL_LENGTH_MAX:
            raise RequestInvalidError(EMAIL_LENGTH_MESSAGE)

        email_clean = email.strip()

        account_email_validate(email_clean)

        if not self.model_obj_is_new:
            message = f'a sign-in finds its account by email, and already holds {self.obj!r}'
            raise RuntimeError(message)

        if not mail_configured():
            raise EmailUnavailableError(MAIL_UNCONFIGURED_MESSAGE)

        code = one_time_code_generate()

        with transaction.atomic():
            account = self._account_locked_by_email(email_clean)

            if account is None:
                raise RequestInvalidError(ACCOUNT_EMAIL_UNKNOWN_MESSAGE)

            hour_start = timezone.now() - timedelta(seconds=SECONDS_PER_HOUR)

            account.one_time_codes.before(hour_start).delete()

            if account.one_time_codes.since(hour_start).count() >= ONE_TIME_CODE_HOUR_COUNT_MAX:
                raise OneTimeCodeLimitError(ONE_TIME_CODE_LIMIT_MESSAGE)

            AccountOneTimeCode.services.factory.create(account=account, code=code)

        one_time_code_email_send(address=account.email, code=code)
