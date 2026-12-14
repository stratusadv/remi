from __future__ import annotations

import pytest

from typing_extensions import TYPE_CHECKING

from app.core.mail import mail_configured
from harness.sendgrid import SENDGRID_API_KEY

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings


def test_mail_configured_reads_the_key_and_refuses_a_setting_that_is_not_text(
    settings: Settings,
) -> None:
    settings.SENDGRID_API_KEY = SENDGRID_API_KEY

    assert mail_configured()

    settings.SENDGRID_API_KEY = ''

    assert not mail_configured()

    settings.SENDGRID_API_KEY = None

    with pytest.raises(TypeError, match='SENDGRID_API_KEY must be a str: NoneType'):
        mail_configured()
