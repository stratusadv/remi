import { describe, expect, it } from 'vitest'
import EmailField from '../../src/components/email_field.vue'
import { assert } from '../../src/lib/assert'
import { ATTACH_TO, MODEL_VALUE, PROPERTIES, mount_auto_unmount } from './fixtures'
import type { VueWrapper } from '@vue/test-utils'


const ON_MODEL_VALUE_UPDATE = 'onUpdate:modelValue'

const ADDRESSES_SETTLED = Object.freeze([
    'avery@acme.com',
    'avery@gmail.com',
    'avery@shaw.ca',
    'avery@ucalgary.ca',
    'avery@',
    'avery',
])


function field_mount(attributes: Record<string, string> = {}): VueWrapper {
    assert(document.body.querySelector('.email-field') === null)
    assert(!Object.hasOwn(attributes, MODEL_VALUE))

    const wrapper: VueWrapper = mount_auto_unmount(EmailField, {
        [ATTACH_TO]: document.body,
        [PROPERTIES]: {
            ...attributes,
            [MODEL_VALUE]: '',
            async [ON_MODEL_VALUE_UPDATE](value: unknown): Promise<void> {
                assert(typeof value === 'string')

                await model_set(wrapper, value)
            },
        },
    })

    assert(wrapper.find('input[type="email"]').exists())

    return wrapper
}

async function model_set(wrapper: VueWrapper, value: string): Promise<void> {
    assert(!wrapper.vm.$.isUnmounted)
    assert(value.length <= 254)

    await wrapper.setProps({ [MODEL_VALUE]: value })
}

function suggestion_text(wrapper: VueWrapper): string {
    assert(!wrapper.vm.$.isUnmounted)

    const region = wrapper.get('.email-suggestion')

    assert(region.attributes('aria-live') === 'polite')

    return region.text()
}

describe('EmailField suggestion', () => {
    it('offers the provider a typo was meant for and takes it in one click', async () => {
        const wrapper = field_mount()
        const input = wrapper.get<HTMLInputElement>('input')

        await input.setValue('avery@gmial.com')

        expect(suggestion_text(wrapper)).toBe('Did you mean avery@gmail.com?')

        await wrapper.get('.email-suggestion button').trigger('click')

        expect(input.element.value).toBe('avery@gmail.com')
        expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual(['avery@gmail.com'])
        expect(suggestion_text(wrapper)).toBe('')
        expect(wrapper.get('.email-suggestion').element.childElementCount).toBe(0)
    })

    it.each(ADDRESSES_SETTLED)('says nothing under %s', async (address) => {
        const wrapper = field_mount()

        await wrapper.get('input').setValue(address)

        expect(suggestion_text(wrapper)).toBe('')
    })
})

describe('EmailField while focused', () => {
    it('waits on an ending still being typed and suggests it once the field is left', async () => {
        const wrapper = field_mount()
        const input = wrapper.get('input')

        await input.trigger('focus')
        await input.setValue('avery@gmail.co')

        expect(suggestion_text(wrapper)).toBe('')

        await input.trigger('blur')

        expect(suggestion_text(wrapper)).toBe('Did you mean avery@gmail.com?')
    })

    it('shows a misspelled provider at once while the field is still being typed in', async () => {
        const wrapper = field_mount()
        const input = wrapper.get('input')

        await input.trigger('focus')
        await input.setValue('avery@hotmial.com')

        expect(suggestion_text(wrapper)).toBe('Did you mean avery@hotmail.com?')
    })
})

describe('EmailField input', () => {
    it('hands its id, class, and placeholder to an email input the browser can fill', () => {
        const wrapper = field_mount({
            class: 'welcome-input',
            id: 'welcome-email',
            placeholder: 'New email address',
        })

        const input = wrapper.get('input')

        expect(input.attributes('id')).toBe('welcome-email')
        expect(input.classes()).toContain('welcome-input')
        expect(input.attributes('placeholder')).toBe('New email address')
        expect(input.attributes('type')).toBe('email')
        expect(input.attributes('autocomplete')).toBe('email')
        expect(input.attributes('spellcheck')).toBe('false')
        expect(wrapper.get('.email-field').classes()).not.toContain('welcome-input')
    })
})
