from __future__ import annotations

import mimetypes

import pytest

from pathlib import Path
from typing_extensions import TYPE_CHECKING
from urllib.parse import urlencode, urlsplit

from limelight import Demo, StaticApplication
from playwright.sync_api import expect

if TYPE_CHECKING:
    from playwright.sync_api import Locator, Page, Route


ACCOUNT_EMAIL = 'avery@gmail.com'
ACCOUNT_EMAIL_MISTYPED = 'avery@gmial.com'
ACCOUNT_EMAIL_NEW = 'avery.quinn@shaw.ca'
ACCOUNT_EMAIL_NEW_MISTYPED = 'avery.quinn@shaw.cs'
ACCOUNT_NAME = 'Avery Quinn'
ACCOUNT_REGION = 'Alberta'
ACCOUNT_SAMPLE_EMAIL = 'jordan@example.com'
CODE_ONE_TIME = 'K7QM-4XWD-9HTR'
DOCS = Path(__file__).resolve().parents[2] / 'docs'
JOURNEY = Path(__file__).resolve().parent / 'journey'
ORIGIN_SITE = 'https://remirememberthat.com'
PLACEHOLDER_CODE = 'One-time code'
PLACEHOLDER_EMAIL_NEW = 'New email address'
PREVIEW_CHANGED = 'Sign-in codes for your remi account now go to the new address.'
PREVIEW_CODE = f'Your one-time code is {CODE_ONE_TIME}. Enter it within 15 minutes.'
SUBJECT_CHANGE = 'Confirm your new remi email'
SUBJECT_CHANGED = 'Your remi email was changed'
SUBJECT_SIGN_IN = 'Your remi one-time code'


def _app_return(demo: Demo, app: Page) -> None:
    assert not app.is_closed()
    assert demo.page is not app

    app.bring_to_front()
    demo.switch_page(app)


def _dialog(page: Page, title: str) -> Locator:
    assert not page.is_closed()
    assert len(title) > 0

    heading = page.get_by_role('heading', name=title)

    return page.get_by_role('dialog').filter(has=heading)


def _inbox_open(demo: Demo, *, account: str, email: str, preview: str, subject: str) -> Page:
    assert not demo.page.is_closed()
    assert '@' in account
    assert email.endswith('.html')
    assert len(preview) > 0
    assert len(subject) > 0

    fields = {'account': account, 'email': email, 'preview': preview, 'subject': subject}
    query = urlencode(fields)
    inbox = demo.page.context.new_page()

    inbox.bring_to_front()
    demo.switch_page(inbox)
    inbox.goto(f'{ORIGIN_SITE}/journey/inbox.html?{query}')

    expect(inbox.locator('#message')).to_contain_text(subject)

    return inbox


def _scene_change(demo: Demo) -> None:
    assert not demo.page.is_closed()
    assert len(demo.page.url) > 0

    page = demo.page
    section = _setting(page, 'Email')

    expect(page.get_by_role('tab', name='Account')).to_have_attribute('aria-selected', 'true')

    demo.reveal(
        section,
        headline='Email in Settings',
        body='Change email opens the Account tab, which shows where one-time codes go.',
    )

    demo.fill(section.get_by_placeholder(PLACEHOLDER_EMAIL_NEW), ACCOUNT_EMAIL_NEW_MISTYPED)

    suggestion = section.locator('.email-suggestion')

    demo.reveal(
        suggestion,
        headline='Canadian providers too',
        body='Shaw, Telus, Rogers, Sympatico, Bell, and Videotron sit beside Gmail and Outlook.',
    )

    demo.click(suggestion.get_by_role('button', name=ACCOUNT_EMAIL_NEW))
    demo.click(section.get_by_role('button', name='Send code'))

    expect(section).to_contain_text(f'Enter the one-time code sent to {ACCOUNT_EMAIL_NEW}.')


def _scene_code(demo: Demo) -> None:
    assert not demo.page.is_closed()
    assert len(demo.page.url) > 0

    app = demo.page

    inbox = _inbox_open(
        demo,
        account=ACCOUNT_EMAIL_NEW,
        email='email-change.html',
        preview=PREVIEW_CODE,
        subject=SUBJECT_CHANGE,
    )

    demo.narrate(
        'The code goes to the new address',
        body='Only someone who reads that inbox can finish the change.',
    )

    demo.click(inbox.locator('#message .subject'))

    demo.reveal(
        inbox.frame_locator('#email').locator('.code'),
        headline='A one-time code',
        body='It works once, within 15 minutes.',
    )

    _app_return(demo, app)

    section = _setting(app, 'Email')

    demo.fill(section.get_by_placeholder(PLACEHOLDER_CODE), CODE_ONE_TIME)
    demo.click(section.get_by_role('button', name='Change email'))

    expect(section).to_contain_text(f'Your email is now {ACCOUNT_EMAIL_NEW}.')

    demo.reveal(
        section,
        headline='The email is changed',
        body='The account takes the new address, and this computer stays signed in.',
    )

    demo.spotlight(
        _setting(app, 'Sign-in code').locator('p'),
        label='Signed in, under the new address',
    )


def _scene_notice(demo: Demo) -> None:
    assert not demo.page.is_closed()
    assert len(demo.page.url) > 0

    inbox = _inbox_open(
        demo,
        account=ACCOUNT_EMAIL,
        email='email-changed.html',
        preview=PREVIEW_CHANGED,
        subject=SUBJECT_CHANGED,
    )

    demo.narrate(
        'The old address is told',
        body='A notice goes to the old address, and it does not name the new one.',
    )

    demo.click(inbox.locator('#message .subject'))

    demo.reveal(
        inbox.frame_locator('#email').get_by_role('article'),
        headline='A notice of the change',
        body='Codes sent to the old address stop working, and the notice says who to write to.',
    )


def _scene_sign_in_code(demo: Demo) -> None:
    assert not demo.page.is_closed()
    assert len(demo.page.url) > 0

    app = demo.page

    inbox = _inbox_open(
        demo,
        account=ACCOUNT_SAMPLE_EMAIL,
        email='email-sign-in.html',
        preview=PREVIEW_CODE,
        subject=SUBJECT_SIGN_IN,
    )

    demo.narrate(
        'The code goes to the account email',
        body='Only someone who reads that inbox can sign in with it.',
    )

    demo.click(inbox.locator('#message .subject'))

    demo.reveal(
        inbox.frame_locator('#email').locator('.code'),
        headline='A one-time code',
        body='It works once, within 15 minutes, and an email gets at most five an hour.',
    )

    _app_return(demo, app)

    demo.fill(app.get_by_label(PLACEHOLDER_CODE, exact=True), CODE_ONE_TIME)
    demo.click(app.get_by_role('button', name='Sign in', exact=True))


def _scene_sign_in_done(demo: Demo) -> None:
    assert not demo.page.is_closed()
    assert len(demo.page.url) > 0

    page = demo.page
    balance = page.locator('.sidebar-balance-text')

    expect(balance).to_contain_text('hours left')

    demo.narrate(
        'Signed in on the new computer',
        body='The same account, with its hours. Each computer keeps its own sign-in.',
    )

    demo.spotlight(balance, label='The hours came with the account')
    demo.click(page.locator('aside').get_by_role('button', name='Settings', exact=True))
    demo.click(page.get_by_role('tab', name='Account'))

    signed_in = _setting(page, 'Sign-in code').locator('p')

    expect(signed_in).to_contain_text(ACCOUNT_SAMPLE_EMAIL)

    demo.spotlight(signed_in, label='The account that uses this email')


def _scene_sign_in_start(demo: Demo) -> None:
    assert not demo.page.is_closed()
    assert demo.page.url == 'about:blank'

    page = demo.page
    query = {'billing': 'signed-out'}

    demo.goto('/', query=query)

    expect(page.locator('.app-shell[data-ready="true"]')).to_be_visible()

    _ = demo.title(
        'Signing in on a new computer',
        subtitle='A one-time code goes to the email on the account. Nobody calls support.',
    )

    demo.narrate(
        'A new computer',
        body='remi opens on the welcome screen, and the account already exists.',
    )

    demo.click(page.get_by_role('button', name='Have a sign-in code?', exact=True))

    link = page.get_by_role('button', name='Email me a one-time code', exact=True)

    demo.reveal(
        link,
        headline='The sign-in code was on the lost computer',
        body='An email with a one-time code stands in for it.',
    )

    demo.click(link)
    demo.fill(page.get_by_label('Email', exact=True), ACCOUNT_SAMPLE_EMAIL)
    demo.click(page.get_by_role('button', name='Email me a code', exact=True))

    prompt = page.get_by_text(f'We sent a code to {ACCOUNT_SAMPLE_EMAIL}.')

    expect(prompt).to_be_visible()


def _scene_sign_up(demo: Demo) -> None:
    assert not demo.page.is_closed()
    assert demo.page.url == 'about:blank'

    page = demo.page
    query = {'billing': 'signed-out'}

    demo.goto('/', query=query)

    expect(page.locator('.app-shell[data-ready="true"]')).to_be_visible()

    _ = demo.title(
        'Fixing a wrong email',
        subtitle='remi catches a typo, names the address, and changes it with a code.',
    )

    email = page.get_by_label('Email', exact=True)

    demo.narrate('Sign up', body='A new account starts with a name, an email, and the province.')
    demo.fill(page.get_by_label('Name', exact=True), ACCOUNT_NAME)
    demo.fill(email, ACCOUNT_EMAIL_MISTYPED)

    suggestion = page.locator('.email-suggestion')

    demo.reveal(
        suggestion,
        headline='A typo is caught',
        body='An email on a misspelled provider gets a suggestion under it as it is typed.',
    )

    demo.click(suggestion.get_by_role('button', name=ACCOUNT_EMAIL))

    expect(email).to_have_value(ACCOUNT_EMAIL)

    demo.spotlight(email, label='One click puts the right address in')
    demo.select(page.get_by_label('Province or territory'), ACCOUNT_REGION)
    demo.click(page.get_by_role('button', name='Get started'))


def _scene_welcome(demo: Demo) -> None:
    assert not demo.page.is_closed()
    assert len(demo.page.url) > 0

    page = demo.page
    welcome = _dialog(page, 'Welcome to remi')

    expect(welcome).to_contain_text(f'emails a one-time code to {ACCOUNT_EMAIL}.')

    demo.reveal(
        welcome.get_by_role('document'),
        headline='The welcome names the email',
        body='A lost computer is recovered with a code sent there. Change email fixes a typo.',
    )

    demo.click(welcome.get_by_role('button', name='Change email', exact=True))


def _setting(page: Page, heading: str) -> Locator:
    assert not page.is_closed()
    assert len(heading) > 0

    title = page.get_by_role('heading', name=heading)

    return page.locator('section > div > div').filter(has=title)


def _site_file(path: str) -> Path | None:
    assert path.startswith('/')
    assert '..' not in path

    journey = path.startswith('/journey/')
    base = JOURNEY if journey else DOCS
    file = base / path.removeprefix('/journey/' if journey else '/')

    return file if file.is_file() else None


def _site_serve(route: Route) -> None:
    assert route.request.url.startswith(f'{ORIGIN_SITE}/')
    assert route.request.method == 'GET'

    file = _site_file(urlsplit(route.request.url).path)

    if file is None:
        route.fulfill(status=404)

        return

    content_type = mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
    body = file.read_bytes()

    route.fulfill(body=body, content_type=content_type)


@pytest.mark.usefixtures('standins')
def test_email_change(base_url: str, page: Page) -> None:
    assert base_url.startswith('http://')
    assert not page.is_closed()

    page.context.route(f'{ORIGIN_SITE}/**', _site_serve)

    application = StaticApplication(base_url=base_url)
    demo = Demo(page, application, name='email-change')

    _scene_sign_up(demo)
    _scene_welcome(demo)
    _scene_change(demo)
    _scene_code(demo)
    _scene_notice(demo)


@pytest.mark.usefixtures('standins')
def test_email_sign_in(base_url: str, page: Page) -> None:
    assert base_url.startswith('http://')
    assert not page.is_closed()

    page.context.route(f'{ORIGIN_SITE}/**', _site_serve)

    application = StaticApplication(base_url=base_url)
    demo = Demo(page, application, name='email-sign-in')

    _scene_sign_in_start(demo)
    _scene_sign_in_code(demo)
    _scene_sign_in_done(demo)
