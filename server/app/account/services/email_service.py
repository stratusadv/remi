from __future__ import annotations

import logging

from datetime import timedelta
from typing_extensions import TYPE_CHECKING

from django.db import IntegrityError, transaction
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
from app.account.services.sign_in_service import (
    ONE_TIME_CODE_EXPIRED_MESSAGE,
    ONE_TIME_CODE_INVALID_MESSAGE,
)
from app.account.sign_in.mail import email_change_email_send, email_changed_email_send
from app.account.sign_in.models import AccountEmailChange
from app.account.tokens import (
    one_time_code_generate,
    one_time_code_is_valid,
    one_time_code_normalize,
    token_hash,
)
from app.core.exceptions import EmailUnavailableError, OneTimeCodeLimitError, RequestInvalidError
from app.core.mail import MAIL_UNCONFIGURED_MESSAGE, mail_configured

if TYPE_CHECKING:
    from app.account.models import Account


EMAIL_CHANGE_CURRENT_MESSAGE = 'This account already uses that email.'

EMAIL_CHANGE_LIMIT_MESSAGE = (
    f'{ONE_TIME_CODE_HOUR_COUNT_MAX} one-time codes were requested for this account '
    'in the last hour. Try again later.'
)

EMAIL_CHANGE_TAKEN_MESSAGE = 'Another account already uses this email.'
logger = logging.getLogger(__name__)


class AccountEmailService(BaseDjangoModelService['Account']):
    obj: Account

    def _account_locked(self) -> Account:
        if self.obj.pk is None:
            message = f'the account must be saved: {self.obj!r}'
            raise ValueError(message)

        if not transaction.get_connection().in_atomic_block:
            message = 'an account is locked inside the transaction that writes it'
            raise RuntimeError(message)

        return self.obj_class.objects.by_id(self.obj.pk).locked().get()

    def _email_available_check(self, email: str) -> None:
        if self.obj.pk is None:
            message = f'the account must be saved: {self.obj!r}'
            raise ValueError(message)

        if email != email.strip():
            message = f'an email is checked for a holder once stripped: {email!r}'
            raise ValueError(message)

        holder = self.obj_class.objects.by_email(email).first()

        if holder is None:
            return

        if holder.pk == self.obj.pk:
            raise RequestInvalidError(EMAIL_CHANGE_CURRENT_MESSAGE)

        raise RequestInvalidError(EMAIL_CHANGE_TAKEN_MESSAGE)

    def _email_save(self, account: Account, email: str) -> None:
        if account.pk != self.obj.pk:
            message = f'the email of account {self.obj.pk} is saved on it, not on {account.pk}'
            raise ValueError(message)

        if email != email.strip():
            message = f'an email is saved stripped: {email!r}'
            raise ValueError(message)

        try:
            account.services.save_model_obj(email=email)
        except IntegrityError:
            if self.obj_class.objects.by_email(email).exists():
                raise RequestInvalidError(EMAIL_CHANGE_TAKEN_MESSAGE) from None

            raise

        if account.email != email:
            message = f'account {account.pk} holds {account.email!r} after saving {email!r}'
            raise RuntimeError(message)

    def change_finish(self, *, code: str, email: str) -> Account:
        if len(code) > ONE_TIME_CODE_INPUT_LENGTH_MAX:
            raise RequestInvalidError(ONE_TIME_CODE_INVALID_MESSAGE)

        if not one_time_code_is_valid(one_time_code_normalize(code)):
            raise RequestInvalidError(ONE_TIME_CODE_INVALID_MESSAGE)

        if len(email.strip()) > ACCOUNT_EMAIL_LENGTH_MAX:
            raise RequestInvalidError(EMAIL_LENGTH_MESSAGE)

        email_clean = email.strip()

        account_email_validate(email_clean)

        with transaction.atomic():
            account = self._account_locked()
            changes = account.email_changes.by_email(email_clean)
            change = changes.by_code_hash(token_hash(one_time_code_normalize(code))).first()

            if change is None:
                raise RequestInvalidError(ONE_TIME_CODE_INVALID_MESSAGE)

            lifetime_start = timezone.now() - timedelta(seconds=ONE_TIME_CODE_LIFETIME_SECONDS)

            if change.created_datetime < lifetime_start:
                raise RequestInvalidError(ONE_TIME_CODE_EXPIRED_MESSAGE)

            address_previous = account.email

            self._email_available_check(change.email)
            self._email_save(account, change.email)

            account.one_time_codes.all().delete()
            account.email_changes.all().delete()

        if '@' in address_previous:
            email_changed_email_send(address=address_previous)
        else:
            logger.warning(
                'Account %s had no address for the email changed notice, and the change stands',
                account.pk,
            )

        return account

    def change_send(self, *, email: str) -> None:
        if len(email.strip()) > ACCOUNT_EMAIL_LENGTH_MAX:
            raise RequestInvalidError(EMAIL_LENGTH_MESSAGE)

        email_clean = email.strip()

        account_email_validate(email_clean)

        self._email_available_check(email_clean)

        if not mail_configured():
            raise EmailUnavailableError(MAIL_UNCONFIGURED_MESSAGE)

        code = one_time_code_generate()

        with transaction.atomic():
            account = self._account_locked()
            hour_start = timezone.now() - timedelta(seconds=SECONDS_PER_HOUR)

            account.email_changes.before(hour_start).delete()

            if account.email_changes.since(hour_start).count() >= ONE_TIME_CODE_HOUR_COUNT_MAX:
                raise OneTimeCodeLimitError(EMAIL_CHANGE_LIMIT_MESSAGE)

            AccountEmailChange.services.factory.create(
                account=account,
                code=code,
                email=email_clean,
            )

        email_change_email_send(address=email_clean, code=code)
