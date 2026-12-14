import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest'
import EmailChangeForm from '../../src/components/email_change_form.vue'
import { use_account } from '../../src/composables/use_account'
import { assert } from '../../src/lib/assert'
import { ipc } from '../../src/lib/ipc'
import { ATTACH_TO, deferred_new, mount_auto_unmount } from './fixtures'
import type { VueWrapper } from '@vue/test-utils'
import type { Account } from '../../src/types'


vi.mock('../../src/lib/ipc')

const ACCOUNT = Object.freeze<Account>({
    balance_seconds: 5400,
    checkout_hours_max: 1000,
    email: 'avery@example.com',
    name: 'Avery',
    payments: true,
    price_currency: 'cad',
    price_hour_cents: 100,
    publishable_key: 'pk_test_51Hscribe',
})

const ACCOUNT_MOVED = Object.freeze<Account>({ ...ACCOUNT, email: 'morgan@example.com' })
const SELECTOR_CODE = 'input[autocomplete="one-time-code"]'

const account_state = use_account()


async function code_step_open(): Promise<VueWrapper> {
    const wrapper = await form_mount()

    await wrapper.get('input[type="email"]').setValue(' morgan@example.com ')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    assert(wrapper.find(SELECTOR_CODE).exists())
    assert(vi.mocked(ipc.account_email_change).mock.calls.length === 1)

    return wrapper
}

async function form_mount(): Promise<VueWrapper> {
    assert(document.body.childElementCount === 0)

    account_state.status.value = { billing: true, signed_in: true }
    account_state.account.value = { ...ACCOUNT }

    const wrapper = mount_auto_unmount(EmailChangeForm, { [ATTACH_TO]: document.body })

    await flushPromises()

    assert(wrapper.find('input[type="email"]').exists())

    return wrapper
}

function submit_label(wrapper: VueWrapper): string {
    assert(!wrapper.vm.$.isUnmounted)

    const shown = wrapper.findAll('button[type="submit"] .btn-label-swap > span:not(.invisible)')

    assert(shown.length === 1)

    return shown[0]?.text() ?? ''
}

function submit_button(wrapper: VueWrapper): HTMLButtonElement {
    assert(!wrapper.vm.$.isUnmounted)

    const button = wrapper.get('button[type="submit"]').element

    assert(button instanceof HTMLButtonElement)

    return button
}

beforeEach(() => {
    onTestFinished(() => {
        account_state.account.value = null
        account_state.status.value = { billing: false, signed_in: false }
        document.body.innerHTML = ''
    })

    vi.resetAllMocks()
})

describe('EmailChangeForm', () => {
    it('sends a code to the new address and changes the email once it is entered', async () => {
        vi.mocked(ipc.account_email_change_finish).mockResolvedValue(ACCOUNT_MOVED)

        const wrapper = await form_mount()

        expect(wrapper.get('h3').text()).toBe('Email')
        expect(wrapper.get('.meta').text()).toBe('One-time codes go to avery@example.com.')
        expect(submit_label(wrapper)).toBe('Send code')
        expect(submit_button(wrapper).disabled).toBe(true)

        await wrapper.get('input[type="email"]').setValue(' morgan@example.com ')
        await wrapper.get('form').trigger('submit')
        await flushPromises()

        expect(ipc.account_email_change).toHaveBeenCalledWith('morgan@example.com')

        const prompt = 'Enter the one-time code sent to morgan@example.com.'

        expect(wrapper.get('.meta').text()).toBe(prompt)
        expect(submit_label(wrapper)).toBe('Change email')
        expect(submit_button(wrapper).disabled).toBe(true)

        await wrapper.get(SELECTOR_CODE).setValue(' k7qm-4xwd-9htr ')
        await wrapper.get('form').trigger('submit')
        await flushPromises()

        expect(ipc.account_email_change_finish).toHaveBeenCalledWith(
            'morgan@example.com',
            'k7qm-4xwd-9htr',
        )

        expect(account_state.account.value).toEqual(ACCOUNT_MOVED)
        expect(wrapper.text()).toContain('Your email is now morgan@example.com.')
        expect(wrapper.get('.meta').text()).toBe('One-time codes go to morgan@example.com.')
        expect(wrapper.get<HTMLInputElement>('input[type="email"]').element.value).toBe('')
        expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    })

    it('offers the provider a mistyped new address was meant for', async () => {
        const wrapper = await form_mount()

        await wrapper.get('input[type="email"]').setValue('morgan@hotmial.com')

        const suggestion = wrapper.get('.email-suggestion')

        expect(suggestion.text()).toBe('Did you mean morgan@hotmail.com?')

        await suggestion.get('button').trigger('click')
        await wrapper.get('form').trigger('submit')
        await flushPromises()

        expect(ipc.account_email_change).toHaveBeenCalledWith('morgan@hotmail.com')
    })
})

describe('EmailChangeForm refusals', () => {
    it('stays on the email step with the reason another account holds the address', async () => {
        const reason = 'Another account already uses this email.'

        vi.mocked(ipc.account_email_change).mockRejectedValue(new Error(`api error: ${reason}`))

        const wrapper = await form_mount()

        await wrapper.get('input[type="email"]').setValue('jordan@example.com')
        await wrapper.get('form').trigger('submit')
        await flushPromises()

        expect(wrapper.get('[role="alert"]').text()).toBe(reason)
        expect(wrapper.find(SELECTOR_CODE).exists()).toBe(false)
        expect(submit_button(wrapper).disabled).toBe(false)
    })

    it('stays on the code step with the email unchanged when the code is wrong', async () => {
        const reason = 'That one-time code is not valid.'

        vi.mocked(ipc.account_email_change_finish).mockRejectedValue(
            new Error(`api error: ${reason}`),
        )

        const wrapper = await code_step_open()

        await wrapper.get(SELECTOR_CODE).setValue('ZZZZ-ZZZZ-ZZZZ')
        await wrapper.get('form').trigger('submit')
        await flushPromises()

        expect(wrapper.get('[role="alert"]').text()).toBe(reason)
        expect(wrapper.find(SELECTOR_CODE).exists()).toBe(true)
        expect(account_state.account.value?.email).toBe('avery@example.com')
    })
})

describe('EmailChangeForm while a code is on its way', () => {
    it('holds the form until the code is sent, then lets the address change again', async () => {
        const sent = deferred_new<undefined>()

        vi.mocked(ipc.account_email_change).mockReturnValue(sent.promise)

        const wrapper = await form_mount()

        await wrapper.get('input[type="email"]').setValue('morgan@example.com')
        await wrapper.get('form').trigger('submit')

        expect(submit_label(wrapper)).toBe('Sending…')
        expect(submit_button(wrapper).disabled).toBe(true)

        await wrapper.get('form').trigger('submit')

        expect(ipc.account_email_change).toHaveBeenCalledTimes(1)

        sent.resolve(undefined)
        await flushPromises()

        const restart = wrapper.get('.email-change-restart')

        expect(restart.text()).toBe('Use another email or send a new code')

        await restart.trigger('click')

        const email = wrapper.get<HTMLInputElement>('input[type="email"]')

        expect(email.element.value).toBe('morgan@example.com')
        expect(submit_label(wrapper)).toBe('Send code')
        expect(wrapper.find('.email-change-restart').exists()).toBe(false)
    })
})
