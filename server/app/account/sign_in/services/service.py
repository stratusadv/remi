from __future__ import annotations

from typing_extensions import TYPE_CHECKING

from django_spire.contrib.constructor.service import BaseDjangoModelService

from app.account.sign_in.services.factory_service import (
    AccountEmailChangeFactoryService,
    AccountOneTimeCodeFactoryService,
    AccountTokenFactoryService,
)

if TYPE_CHECKING:
    from app.account.sign_in.models import AccountEmailChange, AccountOneTimeCode, AccountToken


class AccountEmailChangeService(BaseDjangoModelService['AccountEmailChange']):
    obj: AccountEmailChange

    factory = AccountEmailChangeFactoryService()


class AccountOneTimeCodeService(BaseDjangoModelService['AccountOneTimeCode']):
    obj: AccountOneTimeCode

    factory = AccountOneTimeCodeFactoryService()


class AccountTokenService(BaseDjangoModelService['AccountToken']):
    obj: AccountToken

    factory = AccountTokenFactoryService()
