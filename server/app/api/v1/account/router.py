from ninja import Router, Status

from django.http import HttpRequest
from django.urls import reverse

from app.account.models import Account
from app.api.auth import AccountRequest
from app.api.v1.account.schemas import (
    AccountActionSchema,
    AccountChargeSchema,
    AccountCreateSchema,
    AccountEmailChangeFinishSchema,
    AccountEmailChangeSchema,
    AccountPromoSchema,
    AccountSchema,
    AccountSignedInSchema,
    CheckoutFinishedSchema,
    CheckoutFinishSchema,
    CheckoutSchema,
    CheckoutStartSchema,
    QuestionFinishedSchema,
    QuestionFinishSchema,
    QuestionStartedSchema,
    SignInFinishSchema,
    SignInStartSchema,
)
from app.core.exceptions import RequestInvalidError
from app.core.throttles import AddressRateThrottle
from app.funnel.metric import (
    METRIC_ACTIONS_REPORTED,
    MetricAction,
    metric_action_record,
)


ACTION_UNKNOWN_MESSAGE = 'That is not an action remi counts.'
STATUS_CREATED = 201
STATUS_NO_CONTENT = 204
THROTTLE_RATE_SIGN_IN = '30/m'

router = Router(tags=['account'])


@router.post('/', auth=None, response={STATUS_CREATED: AccountSignedInSchema})
def account_create(request: HttpRequest, payload: AccountCreateSchema) -> Status:
    if not isinstance(payload, AccountCreateSchema):
        message = f'payload must be an AccountCreateSchema: {type(payload).__name__}'
        raise TypeError(message)

    _ = request

    account, token = Account.services.factory.create(
        email=payload.email,
        name=payload.name,
        promo_code=payload.promo_code,
        region=payload.region,
    )

    created = {'account': account, 'token': token}
    return Status(STATUS_CREATED, created)


@router.get('/', response=AccountSchema)
def account_detail(request: AccountRequest) -> Account:
    if request.auth.pk is None:
        message = f'the authenticated account must be saved: {request.auth!r}'
        raise ValueError(message)

    return request.auth


@router.post('/action/', response={STATUS_NO_CONTENT: None})
def account_action(request: AccountRequest, payload: AccountActionSchema) -> Status:
    if not isinstance(payload, AccountActionSchema):
        message = f'payload must be an AccountActionSchema: {type(payload).__name__}'
        raise TypeError(message)

    if request.auth.pk is None:
        message = f'the authenticated account must be saved: {request.auth!r}'
        raise ValueError(message)

    if payload.action not in METRIC_ACTIONS_REPORTED:
        raise RequestInvalidError(ACTION_UNKNOWN_MESSAGE)

    metric_action_record(MetricAction(payload.action))

    return Status(STATUS_NO_CONTENT, None)


@router.post('/charge/', response=AccountSchema)
def account_charge(request: AccountRequest, payload: AccountChargeSchema) -> Account:
    if not isinstance(payload, AccountChargeSchema):
        message = f'payload must be an AccountChargeSchema: {type(payload).__name__}'
        raise TypeError(message)

    request.auth.services.processor.charge(job_id=payload.job_id, seconds=payload.seconds)

    return request.auth


@router.post('/checkout/', response=CheckoutSchema)
def account_checkout(request: AccountRequest, payload: CheckoutStartSchema) -> dict[str, object]:
    if not isinstance(payload, CheckoutStartSchema):
        message = f'payload must be a CheckoutStartSchema: {type(payload).__name__}'
        raise TypeError(message)

    checkout = request.auth.services.checkout
    return_url = request.build_absolute_uri(reverse('checkout:return'))
    session = checkout.session_create(hours=payload.hours, return_url=return_url)

    return {'client_secret': session.client_secret, 'session_id': session.id}


@router.post('/checkout/finish/', response=CheckoutFinishedSchema)
def account_checkout_finish(
    request: AccountRequest,
    payload: CheckoutFinishSchema,
) -> dict[str, object]:
    if not isinstance(payload, CheckoutFinishSchema):
        message = f'payload must be a CheckoutFinishSchema: {type(payload).__name__}'
        raise TypeError(message)

    paid = request.auth.services.checkout.session_finish(payload.session_id)
    return {'account': request.auth, 'paid': paid}


@router.post('/email/', response={STATUS_NO_CONTENT: None})
def account_email_change(request: AccountRequest, payload: AccountEmailChangeSchema) -> Status:
    if not isinstance(payload, AccountEmailChangeSchema):
        message = f'payload must be an AccountEmailChangeSchema: {type(payload).__name__}'
        raise TypeError(message)

    request.auth.services.email.change_send(email=payload.email)

    return Status(STATUS_NO_CONTENT, None)


@router.post('/email/finish/', response=AccountSchema)
def account_email_change_finish(
    request: AccountRequest,
    payload: AccountEmailChangeFinishSchema,
) -> Account:
    if not isinstance(payload, AccountEmailChangeFinishSchema):
        message = f'payload must be an AccountEmailChangeFinishSchema: {type(payload).__name__}'
        raise TypeError(message)

    return request.auth.services.email.change_finish(code=payload.code, email=payload.email)


@router.post('/promo/', response=AccountSchema)
def account_promo(request: AccountRequest, payload: AccountPromoSchema) -> Account:
    if not isinstance(payload, AccountPromoSchema):
        message = f'payload must be an AccountPromoSchema: {type(payload).__name__}'
        raise TypeError(message)

    return request.auth.services.processor.promo_redeem(payload.code)


@router.post('/question/', response=QuestionStartedSchema)
def account_question_start(request: AccountRequest) -> dict[str, object]:
    if request.auth.pk is None:
        message = f'the authenticated account must be saved: {request.auth!r}'
        raise ValueError(message)

    question, pace = request.auth.services.processor.question_start()
    question_id = None if question is None else question.pk

    return {'notice': pace.notice, 'question_id': question_id, 'wait_seconds': pace.wait_seconds}


@router.post('/question/finish/', response=QuestionFinishedSchema)
def account_question_finish(
    request: AccountRequest,
    payload: QuestionFinishSchema,
) -> dict[str, object]:
    if not isinstance(payload, QuestionFinishSchema):
        message = f'payload must be a QuestionFinishSchema: {type(payload).__name__}'
        raise TypeError(message)

    question = request.auth.services.processor.question_finish(
        question_id=payload.question_id,
        tokens=payload.tokens,
    )

    return {'question_id': question.pk, 'tokens': question.tokens}


@router.post(
    '/sign-in/',
    auth=None,
    response={STATUS_NO_CONTENT: None},
    throttle=AddressRateThrottle(THROTTLE_RATE_SIGN_IN, scope='sign_in'),
)
def account_sign_in(request: HttpRequest, payload: SignInStartSchema) -> Status:
    if not isinstance(payload, SignInStartSchema):
        message = f'payload must be a SignInStartSchema: {type(payload).__name__}'
        raise TypeError(message)

    _ = request

    Account.services.sign_in.code_send(email=payload.email)

    return Status(STATUS_NO_CONTENT, None)


@router.post(
    '/sign-in/finish/',
    auth=None,
    response=AccountSignedInSchema,
    throttle=AddressRateThrottle(THROTTLE_RATE_SIGN_IN, scope='sign_in'),
)
def account_sign_in_finish(request: HttpRequest, payload: SignInFinishSchema) -> dict[str, object]:
    if not isinstance(payload, SignInFinishSchema):
        message = f'payload must be a SignInFinishSchema: {type(payload).__name__}'
        raise TypeError(message)

    _ = request

    account, token = Account.services.sign_in.code_finish(code=payload.code, email=payload.email)

    return {'account': account, 'token': token}
