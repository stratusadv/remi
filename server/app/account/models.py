from __future__ import annotations

from typing_extensions import TYPE_CHECKING

from django.db import models
from django.db.models import Q
from django.db.models.functions import Upper

from django_spire.history.mixins import HistoryModelMixin

from app.account import querysets
from app.account.choices import RegionChoices
from app.account.constants import ACCOUNT_EMAIL_LENGTH_MAX, ACCOUNT_NAME_LENGTH_MAX
from app.account.services.service import AccountService
from app.core.querysets import manager_for
from app.funnel.choices import CampaignChoices

if TYPE_CHECKING:
    from app.account.ledger.querysets import AccountLedgerEntryQuerySet
    from app.account.payment.querysets import AccountPaymentQuerySet
    from app.account.question.querysets import AccountQuestionQuerySet
    from app.account.sign_in.models import AccountToken
    from app.account.sign_in.querysets import AccountEmailChangeQuerySet, AccountOneTimeCodeQuerySet
    from app.account.transcription.querysets import AccountTranscriptionChunkQuerySet


class Account(HistoryModelMixin):
    if TYPE_CHECKING:
        email_changes: AccountEmailChangeQuerySet
        ledger_entries: AccountLedgerEntryQuerySet
        one_time_codes: AccountOneTimeCodeQuerySet
        payments: AccountPaymentQuerySet
        questions: AccountQuestionQuerySet
        tokens: models.QuerySet[AccountToken]
        transcription_chunks: AccountTranscriptionChunkQuerySet

    campaign = models.CharField(
        max_length=16,
        choices=CampaignChoices.choices,
        default=CampaignChoices.GENERAL,
    )

    email = models.EmailField(max_length=ACCOUNT_EMAIL_LENGTH_MAX)
    is_complimentary = models.BooleanField(default=False)
    name = models.CharField(max_length=ACCOUNT_NAME_LENGTH_MAX)

    region = models.CharField(
        blank=True,
        choices=RegionChoices.choices,
        default='',
        max_length=16,
    )

    objects = manager_for(querysets.AccountQuerySet)
    services = AccountService()

    class Meta:
        db_table = 'account'
        ordering = ['-created_datetime']
        verbose_name = 'Account'
        verbose_name_plural = 'Accounts'

        constraints = [
            models.CheckConstraint(
                condition=Q(region='') | Q(region__in=RegionChoices.values),
                name='account_region_known',
            ),
            models.UniqueConstraint(Upper('email'), name='account_email_unique'),
        ]

    def __str__(self) -> str:
        return f'{self.name} <{self.email}>'
