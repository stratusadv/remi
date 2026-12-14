<script setup lang="ts">
import {
    computed,
    nextTick,
    onBeforeUnmount,
    onMounted,
    reactive,
    ref,
    shallowRef,
    useId,
    useTemplateRef,
    watch,
} from 'vue'
import { use_account } from '../composables/use_account'
import { use_dialog } from '../composables/use_dialog'
import { use_pipeline } from '../composables/use_pipeline'
import { assert } from '../lib/assert'
import { error_shown } from '../lib/errors'
import { REGIONS_CANADA, region_is_known } from '../lib/regions'
import ClearableInput from './clearable_input.vue'
import EmailField from './email_field.vue'
import NoticeBanner from './notice_banner.vue'
import PrivacyLink from './privacy_link.vue'
import RemiMark from './remi_mark.vue'
import StratusCredit from './stratus_credit.vue'
import type { AccountSignUp } from '../types'


type WelcomeStep = 'email' | 'email_code' | 'sign_in' | 'sign_up'

interface StepLink {
    label: string
    target: WelcomeStep
}

const HINT_EMAIL = 'We\'ll email you a one-time code.'
const HINT_SIGN_IN = 'Enter the sign-in code for your account.'
const ICON_ARROW = 'M5 12h14M13 6l6 6-6 6'
const LABEL_EMAIL_CHANGE = 'Change email'
const MESSAGE_WELCOME = 'Your account is ready. Buy hours to start transcribing.'

const STEP_ACTIONS: Readonly<Record<WelcomeStep, string>> = Object.freeze({
    email: 'Email me a code',
    email_code: 'Sign in',
    sign_in: 'Sign in',
    sign_up: 'Get started',
})

const STEP_ACTIONS_BUSY: Readonly<Record<WelcomeStep, string>> = Object.freeze({
    email: 'Sending…',
    email_code: 'Signing in…',
    sign_in: 'Signing in…',
    sign_up: 'Setting up…',
})

const STEP_LINKS: Readonly<Record<WelcomeStep, StepLink | null>> = Object.freeze({
    email: { label: 'Use a sign-in code instead', target: 'sign_in' },
    email_code: { label: 'Send another code', target: 'email' },
    sign_in: { label: 'Email me a one-time code', target: 'email' },
    sign_up: null,
})

const {
    account,
    balance_text,
    create: account_create,
    sign_in: account_sign_in,
    sign_in_email: account_sign_in_email,
    sign_in_email_finish: account_sign_in_email_finish,
} = use_account()

const { message: dialog_message } = use_dialog()
const { view_intent_open } = use_pipeline()
const body_element = useTemplateRef<HTMLElement>('body_element')
const body_height_sign_up = ref(0)
const body_offset = ref('0px')
const email_id = useId()
const email_draft = ref('')
const email_sent = ref('')
const layout_observer = shallowRef<ResizeObserver | null>(null)
const one_time_code_draft = ref('')
const problem = ref<string | null>(null)
const side_element = useTemplateRef<HTMLElement>('side_element')
const sign_in_draft = ref('')
const sign_up_draft = reactive<AccountSignUp>({ email: '', name: '', promo_code: '', region: '' })
const step = ref<WelcomeStep>('sign_up')
const step_link = computed(() => STEP_LINKS[step.value])
const submitting = ref(false)

const step_hint = computed(() => {
    switch (step.value) {
        case 'email':
            return HINT_EMAIL
        case 'email_code':
            return `We sent a code to ${email_sent.value}.`
        case 'sign_in':
            return HINT_SIGN_IN
        case 'sign_up':
            return ''
    }
})

const ready = computed(() => {
    switch (step.value) {
        case 'email':
            return email_draft.value.trim() !== ''
        case 'email_code':
            return one_time_code_draft.value.trim() !== ''
        case 'sign_in':
            return sign_in_draft.value.trim() !== ''
        case 'sign_up':
            return sign_up_ready()
    }
})


onMounted(() => {
    const side = side_element.value
    const body = body_element.value

    assert(side !== null)
    assert(body !== null)

    layout_observer.value = new ResizeObserver(layout_measure)
    layout_observer.value.observe(side)
    layout_observer.value.observe(body)
})

onBeforeUnmount(() => {
    layout_observer.value?.disconnect()
    layout_observer.value = null
})

watch(problem, (shown) => {
    assert(shown === null || shown.length > 0)

    if (shown === null) return

    void nextTick(problem_reveal)
})

function email_change_open(): void {
    assert(account.value !== null)

    view_intent_open('settings_account')
}

async function email_submit(): Promise<void> {
    const email = email_draft.value.trim()

    assert(step.value === 'email')
    assert(submitting.value)
    assert(email.length > 0)

    return account_sign_in_email(email).then(() => {
        email_submitted(email)
    })
}

function email_submitted(email: string): void {
    assert(step.value === 'email')
    assert(email.length > 0)

    email_sent.value = email
    one_time_code_draft.value = ''
    step.value = 'email_code'
}

function layout_measure(): void {
    const side = side_element.value
    const body = body_element.value

    if (side === null || body === null) return

    if (step.value === 'sign_up' && problem.value === null) {
        body_height_sign_up.value = body.offsetHeight
    }

    const style = getComputedStyle(side)
    const padding = Number.parseFloat(style.paddingTop) + Number.parseFloat(style.paddingBottom)
    const room = side.clientHeight - padding
    const offset = Math.max(0, Math.floor((room - body_height_sign_up.value) / 2))

    assert(Number.isFinite(offset))

    body_offset.value = `${String(offset)}px`
}

function problem_reveal(): void {
    const side = side_element.value

    if (side === null) return

    side.scrollTo({ behavior: 'instant', top: side.scrollHeight })
}

function sign_in_toggle(): void {
    step_go(step.value === 'sign_up' ? 'sign_in' : 'sign_up')
}

function sign_up_ready(): boolean {
    assert(step.value === 'sign_up')
    assert(sign_up_draft.region === '' || region_is_known(sign_up_draft.region))

    if (sign_up_draft.name.trim() === '') return false
    if (sign_up_draft.email.trim() === '') return false

    return sign_up_draft.region !== ''
}

async function sign_up_submit(): Promise<void> {
    const sign_up = sign_up_trimmed()

    assert(step.value === 'sign_up')
    assert(submitting.value)

    await account_create(sign_up)

    void welcome_show(sign_up.promo_code)
}

function sign_up_trimmed(): AccountSignUp {
    assert(sign_up_draft.name.trim().length > 0)
    assert(sign_up_draft.email.trim().length > 0)
    assert(region_is_known(sign_up_draft.region))

    return {
        email: sign_up_draft.email.trim(),
        name: sign_up_draft.name.trim(),
        promo_code: sign_up_draft.promo_code.trim(),
        region: sign_up_draft.region,
    }
}

function step_go(target: WelcomeStep): void {
    assert(target !== step.value)
    assert(!submitting.value)

    problem.value = null
    step.value = target
}

function step_link_follow(): void {
    const link = step_link.value

    assert(link !== null)

    step_go(link.target)
}

async function submit(): Promise<void> {
    if (!ready.value) return
    if (submitting.value) return

    submitting.value = true
    problem.value = null

    await submit_step()
        .catch((error: unknown) => {
            problem.value = error_shown(error)
        })
        .finally(() => {
            submitting.value = false
        })
}

async function submit_step(): Promise<void> {
    assert(submitting.value)
    assert(problem.value === null)

    switch (step.value) {
        case 'email':
            return email_submit()
        case 'email_code':
            assert(email_sent.value !== '')

            return account_sign_in_email_finish(email_sent.value, one_time_code_draft.value)
        case 'sign_in':
            assert(sign_in_draft.value.trim().length > 0)

            return account_sign_in(sign_in_draft.value)
        case 'sign_up':
            return sign_up_submit()
    }
}

async function welcome_show(promo_code: string): Promise<void> {
    assert(promo_code === promo_code.trim())
    assert(balance_text.value !== '')
    assert(account.value !== null)

    const applied = `Your promo code ${promo_code} has been applied.`
    const balance = `You have ${balance_text.value} of transcription to start.`
    const greeting = promo_code === '' ? MESSAGE_WELCOME : `${applied} ${balance}`
    const email = account.value.email
    const recovery = `If you lose this computer, remi emails a one-time code to ${email}.`
    const action = { label: LABEL_EMAIL_CHANGE, run: email_change_open }
    const text = `${greeting}\n\n${recovery}`

    return dialog_message(text, { action, kind: 'success', title: 'Welcome to remi' })
}
</script>

<template>
    <section class="welcome">
        <div ref="side_element" class="welcome-side">
            <div class="welcome-facets" aria-hidden="true">
                <i />
                <i />
                <i />
                <i />
                <i />
                <i />
            </div>
            <div ref="body_element" class="welcome-body">
                <RemiMark class="welcome-mark" />
                <p class="eyebrow welcome-eyebrow">Private meeting notes</p>
                <h1 class="welcome-title">
                    Welcome to <span class="welcome-brand">remi</span>
                </h1>
                <p v-if="step === 'sign_up'" class="welcome-text">
                    Enter your name, email, and province or territory to start. A promo code adds
                    free hours.
                </p>
                <p v-else class="welcome-text welcome-hint" role="status" :title="step_hint">
                    {{ step_hint }}
                </p>

                <form class="welcome-form" @submit.prevent="submit">
                    <template v-if="step === 'sign_up'">
                        <label class="welcome-field">
                            <span class="welcome-label">Name</span>
                            <ClearableInput
                                v-model="sign_up_draft.name"
                                class="welcome-input"
                                type="text"
                                autocomplete="name"
                            />
                        </label>
                        <div class="welcome-field">
                            <label class="welcome-label" :for="email_id">Email</label>
                            <EmailField
                                :id="email_id"
                                v-model="sign_up_draft.email"
                                class="welcome-input"
                            />
                        </div>
                        <label class="welcome-field">
                            <span class="welcome-label">Province or territory</span>
                            <select
                                v-model="sign_up_draft.region"
                                class="welcome-input"
                                autocomplete="address-level1"
                            >
                                <option
                                    v-for="(name, code) in REGIONS_CANADA"
                                    :key="code"
                                    :value="code"
                                >
                                    {{ name }}
                                </option>
                            </select>
                        </label>
                        <label class="welcome-field">
                            <span class="welcome-label">Promo code (optional)</span>
                            <ClearableInput
                                v-model="sign_up_draft.promo_code"
                                class="welcome-input"
                                type="text"
                                spellcheck="false"
                                autocomplete="off"
                            />
                        </label>
                    </template>
                    <template v-else-if="step === 'sign_in'">
                        <label class="welcome-field">
                            <span class="welcome-label">Sign-in code</span>
                            <ClearableInput
                                v-model="sign_in_draft"
                                class="welcome-input"
                                type="password"
                                spellcheck="false"
                                autocomplete="off"
                            />
                        </label>
                    </template>
                    <template v-else-if="step === 'email'">
                        <div class="welcome-field">
                            <label class="welcome-label" :for="email_id">Email</label>
                            <EmailField
                                :id="email_id"
                                v-model="email_draft"
                                class="welcome-input"
                            />
                        </div>
                    </template>
                    <template v-else>
                        <label class="welcome-field">
                            <span class="welcome-label">One-time code</span>
                            <ClearableInput
                                v-model="one_time_code_draft"
                                class="welcome-input"
                                type="text"
                                spellcheck="false"
                                autocomplete="one-time-code"
                            />
                        </label>
                    </template>
                    <button
                        type="submit"
                        class="btn-primary welcome-action"
                        :disabled="submitting || !ready"
                    >
                        {{ submitting ? STEP_ACTIONS_BUSY[step] : STEP_ACTIONS[step] }}
                        <svg
                            v-if="!submitting"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            stroke-width="2"
                            stroke-linecap="round"
                            stroke-linejoin="round"
                            aria-hidden="true"
                        >
                            <path :d="ICON_ARROW" />
                        </svg>
                    </button>
                </form>

                <button
                    v-if="step_link !== null"
                    type="button"
                    class="welcome-link"
                    :disabled="submitting"
                    @click="step_link_follow"
                >
                    {{ step_link.label }}
                </button>

                <button
                    type="button"
                    class="welcome-switch"
                    :disabled="submitting"
                    @click="sign_in_toggle"
                >
                    {{ step === 'sign_up' ? 'Have a sign-in code?' : 'Create an account instead' }}
                </button>

                <NoticeBanner
                    v-if="problem !== null"
                    class="welcome-problem"
                    @dismiss="problem = null"
                >
                    {{ problem }}
                </NoticeBanner>
            </div>
        </div>

        <footer class="welcome-art">
            <StratusCredit class="footer-credit" />
            <span class="welcome-art-divider" aria-hidden="true" />
            <PrivacyLink class="footer-credit" />
        </footer>
    </section>
</template>

<style scoped>
.welcome {
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    flex: 1;
    min-height: 0;
}

.welcome-side {
    position: relative;
    isolation: isolate;
    display: grid;
    place-items: start center;
    padding: 2rem 1.25rem;
    overflow-y: auto;
}

.welcome-facets {
    position: absolute;
    inset: 0;
    z-index: -1;
    overflow: hidden;
    pointer-events: none;
}

.welcome-facets i {
    position: absolute;
    inset: 0;
    background: var(--fill);
    clip-path: var(--shape);
}

.welcome-facets i:nth-child(1) {
    --shape: polygon(0 0, 24% 0, 13% 100%, 0 100%);
    --fill: var(--color-elevated);
}

.welcome-facets i:nth-child(2) {
    --shape: polygon(7% 12%, 15% 8%, 17% 26%, 8% 29%);
    --fill: var(--color-saffron);
}

.welcome-facets i:nth-child(3) {
    --shape: polygon(86% 0, 100% 0, 100% 30%, 92% 34%);
    --fill: color-mix(in oklab, var(--color-cyan) 35%, transparent);
}

.welcome-facets i:nth-child(4) {
    --shape: polygon(80% 42%, 100% 38%, 100% 66%, 84% 68%);
    --fill:
        radial-gradient(
            circle,
            color-mix(in oklab, var(--color-content) 30%, transparent) 1.4px,
            transparent 2px
        )
        0 0 / 12px 12px;
}

.welcome-facets i:nth-child(5) {
    --shape: polygon(85% 76%, 92% 72%, 94% 88%, 87% 91%);
    --fill: var(--color-rose);
}

.welcome-facets i:nth-child(6) {
    --shape: polygon(0 80%, 9% 76%, 12% 100%, 0 100%);
    --fill: repeating-linear-gradient(38deg, #2f2478 0 7px, #5b4bc4 7px 12px);
}

.welcome-eyebrow {
    margin-bottom: 0.75rem;
}

.welcome-art {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1.25rem;
    height: 3rem;
    border-top: 1px solid var(--color-border);
    background: var(--color-panel);
}

.welcome-art-divider {
    width: 1px;
    height: 1rem;
    background: var(--color-border-strong);
}

.welcome-mark {
    margin-bottom: 1.5rem;
    color: var(--color-content-strong);
    font-size: 3rem;
}

.welcome-body {
    display: grid;
    justify-items: start;
    width: 100%;
    max-width: 22rem;
    margin-top: v-bind(body_offset);
}

.welcome-title {
    margin: 0;
    color: var(--color-content-strong);
    font-family: var(--font-display);
    font-size: 2.75rem;
    font-weight: 600;
    letter-spacing: -0.025em;
    line-height: 1.02;
}

.welcome-brand {
    color: var(--color-display-accent);
    font-style: italic;
}

.welcome-text {
    min-height: 3em;
    margin: 0.625rem 0 0;
    color: var(--color-content-muted);
    font-size: 0.9375rem;
    line-height: 1.5;
}

.welcome-hint {
    width: 100%;
    min-height: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.welcome-form {
    display: grid;
    gap: 1.25rem;
    width: 100%;
    margin-top: 1.75rem;
}

.welcome-field {
    display: grid;
    gap: 0.25rem;
}

.welcome-form :deep(.email-suggestion) {
    margin-bottom: -0.5rem;
}

.welcome-label {
    color: var(--color-content-meta);
    font-size: 0.75rem;
    font-weight: 500;
}

.welcome-form :deep(.welcome-input) {
    height: 2.25rem;
    padding: 0 2rem 0 0;
    border: 0;
    border-bottom: 1px solid var(--color-border-strong);
    border-radius: 0;
    background: transparent;
    color: var(--color-content-strong);
    font: inherit;
    font-size: 0.9375rem;
    transition: border-color 140ms ease;
}

.welcome-form :deep(.welcome-input::placeholder) {
    color: var(--color-content-subtle);
}

.welcome-form :deep(.welcome-input:hover:not(:focus)) {
    border-bottom-color: var(--color-content-subtle);
}

.welcome-form :deep(.welcome-input:focus) {
    outline: none;
    border-bottom-color: var(--color-accent);
}

.welcome-form select.welcome-input {
    appearance: none;
    -webkit-appearance: none;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12' fill='none' stroke='%238c8c8c' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M2.5 4.5l3.5 3.5 3.5-3.5'/%3E%3C/svg%3E");
    background-position: right 0.625rem center;
    background-repeat: no-repeat;
}

.welcome-form select.welcome-input optgroup,
.welcome-form select.welcome-input option {
    background-color: var(--color-panel);
    color: var(--color-content);
}

.welcome-action {
    justify-self: start;
    gap: 0.5rem;
    height: 2.5rem;
    margin-top: 0.5rem;
    padding: 0 1.125rem 0 1.25rem;
}

.welcome-action svg {
    width: 1rem;
    height: 1rem;
}

.welcome-link,
.welcome-switch {
    margin-top: 1.25rem;
    padding: 0;
    background: transparent;
    color: var(--color-content-muted);
    font-size: 0.8125rem;
    text-decoration: underline;
    text-underline-offset: 0.2em;
    transition: color 140ms ease;
}

.welcome-link:hover,
.welcome-switch:hover {
    color: var(--color-content-strong);
}

.welcome-link + .welcome-switch {
    margin-top: 0.5rem;
}

.welcome-problem {
    width: 100%;
    margin: 1.25rem 0 0;
}

.welcome-art {
    animation: entrance-fade 900ms ease 80ms backwards;
}

.welcome-mark,
.welcome-eyebrow,
.welcome-title,
.welcome-text {
    will-change: transform;
    animation: entrance-rise 760ms cubic-bezier(0.16, 1, 0.3, 1) 200ms backwards;
}

.welcome-mark {
    animation-delay: 120ms;
}

.welcome-eyebrow {
    animation-delay: 160ms;
}

.welcome-text {
    animation-delay: 280ms;
}

.welcome-form {
    animation: entrance-fade 760ms ease 360ms backwards;
}

@keyframes entrance-fade {
    from {
        opacity: 0;
    }
}

@keyframes entrance-rise {
    from {
        opacity: 0;
        transform: translateY(12px);
    }
}

@media (prefers-reduced-motion: reduce) {
    .welcome-art,
    .welcome-mark,
    .welcome-eyebrow,
    .welcome-title,
    .welcome-text,
    .welcome-form {
        animation: none;
    }
}

@media (max-height: 760px) {
    .welcome-side {
        padding-block: 0.75rem;
    }

    .welcome-mark {
        margin-bottom: 1rem;
        font-size: 2.25rem;
    }

    .welcome-eyebrow {
        margin-bottom: 0.5rem;
    }

    .welcome-form {
        gap: 0.75rem;
        margin-top: 1rem;
    }

    .welcome-form :deep(.email-suggestion) {
        margin-bottom: -0.25rem;
    }

    .welcome-link,
    .welcome-switch {
        margin-top: 0.75rem;
    }
}
</style>
