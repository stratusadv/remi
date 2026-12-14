<script setup lang="ts">
import { computed, ref } from 'vue'
import { use_account } from '../composables/use_account'
import { assert } from '../lib/assert'
import { error_shown } from '../lib/errors'
import ClearableInput from './clearable_input.vue'
import EmailField from './email_field.vue'
import InfoHint from './info_hint.vue'


type EmailChangeStep = 'code' | 'email'

const HINT_EMAIL = 'If you lose this computer, remi emails a one-time code to this address so '
    + 'you can sign in on another one.'

const STEP_ACTIONS: Readonly<Record<EmailChangeStep, string>> = Object.freeze({
    code: 'Change email',
    email: 'Send code',
})

const STEP_ACTIONS_BUSY: Readonly<Record<EmailChangeStep, string>> = Object.freeze({
    code: 'Changing…',
    email: 'Sending…',
})

const ACTION_LABELS: readonly string[] = Object.freeze([
    ...Object.values(STEP_ACTIONS),
    ...Object.values(STEP_ACTIONS_BUSY),
])

const { account, email_change, email_change_finish } = use_account()
const busy = ref(false)
const code_draft = ref('')
const email_draft = ref('')
const email_sent = ref('')
const notice = ref<string | null>(null)
const problem = ref<string | null>(null)
const step = ref<EmailChangeStep>('email')
const action_label = computed(() => (busy.value ? STEP_ACTIONS_BUSY : STEP_ACTIONS)[step.value])

const instruction = computed(() => {
    if (step.value === 'code') return `Enter the one-time code sent to ${email_sent.value}.`
    if (account.value === null) return ''

    return `One-time codes go to ${account.value.email}.`
})

const ready = computed(() => {
    if (busy.value) return false
    if (account.value === null) return false

    const draft = step.value === 'email' ? email_draft.value : code_draft.value

    return draft.trim() !== ''
})


function code_accepted(): void {
    assert(step.value === 'code')
    assert(account.value !== null)

    notice.value = `Your email is now ${account.value.email}.`
    code_draft.value = ''
    email_draft.value = ''
    email_sent.value = ''
    step.value = 'email'
}

async function code_submit(): Promise<void> {
    assert(step.value === 'code')
    assert(email_sent.value !== '')

    return email_change_finish(email_sent.value, code_draft.value).then(code_accepted)
}

function email_sent_record(email: string): void {
    assert(step.value === 'email')
    assert(email !== '')

    code_draft.value = ''
    email_sent.value = email
    step.value = 'code'
}

async function email_submit(): Promise<void> {
    const email = email_draft.value.trim()

    assert(step.value === 'email')
    assert(email !== '')

    return email_change(email).then(() => {
        email_sent_record(email)
    })
}

function restart(): void {
    assert(step.value === 'code')
    assert(!busy.value)

    problem.value = null
    step.value = 'email'
}

async function submit(): Promise<void> {
    if (!ready.value) return

    busy.value = true
    notice.value = null
    problem.value = null

    const submitted = step.value === 'email' ? email_submit() : code_submit()

    await submitted
        .catch((error: unknown) => {
            problem.value = error_shown(error)
        })
        .finally(() => {
            busy.value = false
        })
}
</script>

<template>
    <div class="mb-4">
        <h3 class="mb-3 flex items-center">
            Email
            <InfoHint :text="HINT_EMAIL" />
        </h3>
        <p class="meta mb-3 meta-line">{{ instruction }}</p>
        <form class="flex gap-2 flex-wrap items-start" @submit.prevent="submit">
            <EmailField
                v-if="step === 'email'"
                v-model="email_draft"
                class="input"
                placeholder="New email address"
            >
                <span v-if="problem === null">{{ notice }}</span>
                <span v-else role="alert">{{ problem }}</span>
            </EmailField>
            <span v-else class="email-change-code">
                <ClearableInput
                    v-model="code_draft"
                    type="text"
                    class="input"
                    placeholder="One-time code"
                    autocomplete="one-time-code"
                    spellcheck="false"
                />
                <span class="field-line">
                    <span v-if="problem !== null" role="alert">{{ problem }}</span>
                    <button
                        type="button"
                        class="link-button email-change-restart"
                        :disabled="busy"
                        @click="restart"
                    >
                        Use another email or send a new code
                    </button>
                </span>
            </span>
            <div class="actions-row">
                <button type="submit" class="btn-default" :disabled="!ready">
                    <span class="btn-label-swap">
                        <span
                            v-for="label in ACTION_LABELS"
                            :key="label"
                            :class="{ invisible: label !== action_label }"
                        >
                            {{ label }}
                        </span>
                    </span>
                </button>
            </div>
        </form>
    </div>
</template>

<style scoped>
.email-change-code {
    display: grid;
    flex: 1 1 auto;
    min-width: 0;
}

.email-change-code [role="alert"] {
    margin-right: 0.5rem;
}
</style>
