from __future__ import annotations

from sendgrid_backend.mail import SendgridBackend

from django.conf import settings


MAIL_FAILED_MESSAGE = 'The email did not send. Try again in a minute.'
MAIL_UNCONFIGURED_MESSAGE = 'The server is not set up to send email.'
SENDGRID_TIMEOUT_SECONDS = 10


def mail_configured() -> bool:
    api_key = settings.SENDGRID_API_KEY

    if not isinstance(api_key, str):
        message = f'SENDGRID_API_KEY must be a str: {type(api_key).__name__}'
        raise TypeError(message)

    return api_key != ''


class SendgridTimeoutBackend(SendgridBackend):
    def __init__(self, *arguments: object, **keyword_arguments: object) -> None:
        super().__init__(*arguments, **keyword_arguments)

        self.sg.client.timeout = SENDGRID_TIMEOUT_SECONDS
