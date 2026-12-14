from __future__ import annotations

from typing_extensions import TYPE_CHECKING

from django.db import models
from django.utils import timezone

from app.account.constants import ACCOUNT_EMAIL_LENGTH_MAX, ACCOUNT_TOKEN_HASH_LENGTH
from app.account.sign_in import querysets
from app.account.sign_in.services.service import (
    AccountEmailChangeService,
    AccountOneTimeCodeService,
    AccountTokenService,
)
from app.core.querysets import manager_for


class AccountEmailChange(models.Model):
    if TYPE_CHECKING:
        account_id: int

    account = models.ForeignKey(
        'account.Account',
        on_delete=models.CASCADE,
        related_name='email_changes',
        related_query_name='email_change',
    )

    code_hash = models.CharField(max_length=ACCOUNT_TOKEN_HASH_LENGTH, unique=True, editable=False)
    created_datetime = models.DateTimeField(default=timezone.now, editable=False)
    email = models.EmailField(max_length=ACCOUNT_EMAIL_LENGTH_MAX, editable=False)

    objects = manager_for(querysets.AccountEmailChangeQuerySet)
    services = AccountEmailChangeService()

    class Meta:
        db_table = 'account_email_change'
        ordering = ['-created_datetime']
        verbose_name = 'Account Email Change'
        verbose_name_plural = 'Account Email Changes'

    def __str__(self) -> str:
        return f'email change for account {self.account_id}'


class AccountOneTimeCode(models.Model):
    if TYPE_CHECKING:
        account_id: int

    account = models.ForeignKey(
        'account.Account',
        on_delete=models.CASCADE,
        related_name='one_time_codes',
        related_query_name='one_time_code',
    )

    code_hash = models.CharField(max_length=ACCOUNT_TOKEN_HASH_LENGTH, unique=True, editable=False)
    created_datetime = models.DateTimeField(default=timezone.now, editable=False)

    objects = manager_for(querysets.AccountOneTimeCodeQuerySet)
    services = AccountOneTimeCodeService()

    class Meta:
        db_table = 'account_one_time_code'
        ordering = ['-created_datetime']
        verbose_name = 'Account One-time Code'
        verbose_name_plural = 'Account One-time Codes'

    def __str__(self) -> str:
        return f'one-time code for account {self.account_id}'


class AccountToken(models.Model):
    if TYPE_CHECKING:
        account_id: int

    account = models.ForeignKey(
        'account.Account',
        on_delete=models.CASCADE,
        related_name='tokens',
        related_query_name='token',
    )

    created_datetime = models.DateTimeField(default=timezone.now, editable=False)
    token_hash = models.CharField(max_length=ACCOUNT_TOKEN_HASH_LENGTH, unique=True, editable=False)

    services = AccountTokenService()

    class Meta:
        db_table = 'account_token'
        ordering = ['-created_datetime']
        verbose_name = 'Account Token'
        verbose_name_plural = 'Account Tokens'

    def __str__(self) -> str:
        return f'token for account {self.account_id}'
