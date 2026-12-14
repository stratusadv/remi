import { beforeEach, describe, expect, it, vi } from 'vitest'
import { use_dialog } from '../../src/composables/use_dialog'


const dialog = use_dialog()

beforeEach(() => {
    dialog.close(false)
})

describe('confirm', () => {
    it('opens a dangerous warning dialog with default labels', () => {
        void dialog.confirm('Delete it?')

        expect(dialog.current.value).toMatchObject({
            title: 'remi',
            message: 'Delete it?',
            kind: 'warning',
            ok_label: 'OK',
            cancel_label: 'Cancel',
            danger: true,
        })

        expect(dialog.current.value?.id).toMatch(/^[0-9a-f-]{36}$/u)
    })

    it('applies the given options and is not dangerous for info', () => {
        void dialog.confirm('Continue?', {
            title: 'Heads up',
            kind: 'info',
            ok_label: 'Yes',
            cancel_label: 'No',
        })

        expect(dialog.current.value).toMatchObject({
            title: 'Heads up',
            kind: 'info',
            ok_label: 'Yes',
            cancel_label: 'No',
            danger: false,
        })
    })

    it('marks an error confirm as dangerous', () => {
        void dialog.confirm('Really?', { kind: 'error' })

        expect(dialog.current.value?.danger).toBe(true)
    })

    it('resolves true when closed with true and clears the state', async () => {
        const pending = dialog.confirm('Go?')

        dialog.close(true)

        const answer = await pending

        expect(answer).toBe(true)
        expect(dialog.current.value).toBeNull()
    })

    it('resolves false when closed with false', async () => {
        const pending = dialog.confirm('Go?')

        dialog.close(false)

        const answer = await pending

        expect(answer).toBe(false)
    })
})

describe('confirm', () => {
    it('resolves a superseded dialog with false when a new one opens', async () => {
        const first = dialog.confirm('First')
        const second = dialog.confirm('Second')

        const answer_first = await first

        expect(answer_first).toBe(false)
        expect(dialog.current.value?.message).toBe('Second')

        dialog.close(true)

        const answer_second = await second

        expect(answer_second).toBe(true)
    })
})

describe('message', () => {
    it('opens an info dialog without a cancel button', () => {
        void dialog.message('Saved.')

        expect(dialog.current.value).toMatchObject({
            title: 'remi',
            message: 'Saved.',
            kind: 'info',
            ok_label: 'OK',
            cancel_label: null,
            danger: false,
        })
    })

    it('resolves once closed regardless of the value', async () => {
        const options = { title: 'Done', kind: 'warning', ok_label: 'Fine' } as const
        const pending = dialog.message('Saved.', options)

        expect(dialog.current.value?.title).toBe('Done')
        expect(dialog.current.value?.kind).toBe('warning')
        expect(dialog.current.value?.ok_label).toBe('Fine')

        dialog.close(false)

        await expect(pending).resolves.toBeUndefined()
    })
})

describe('close', () => {
    it('is a no-op when nothing is open', () => {
        expect(() => {
            dialog.close(true)
        }).not.toThrow()

        expect(dialog.current.value).toBeNull()
    })
})

describe('use_dialog prompt', () => {
    it('resolves to the edited text when the dialog is accepted', async () => {
        const answer = dialog.prompt('Link URL', 'https://')

        expect(dialog.current.value?.input_shown).toBe(true)
        expect(dialog.input.value).toBe('https://')

        dialog.input.value = 'https://example.com'
        dialog.close(true)

        await expect(answer).resolves.toBe('https://example.com')
    })

    it('resolves to null when the dialog is cancelled', async () => {
        const answer = dialog.prompt('Link URL', 'https://')

        dialog.input.value = 'https://example.com'
        dialog.close(false)

        await expect(answer).resolves.toBeNull()
    })

    it('hides the field on a plain confirmation', () => {
        void dialog.confirm('Delete this?')

        expect(dialog.current.value?.input_shown).toBe(false)

        dialog.close(false)
    })
})

describe('use_dialog action', () => {
    it('keeps the action a message was given and gives every other dialog none', () => {
        const action = { label: 'Change email', run: vi.fn<() => void>() }

        void dialog.message('Saved.', { action })

        expect(dialog.current.value?.action?.run).toBe(action.run)
        expect(dialog.current.value?.action?.label).toBe('Change email')

        void dialog.message('Saved.')

        expect(dialog.current.value?.action).toBeNull()

        void dialog.confirm('Delete this?')

        expect(dialog.current.value?.action).toBeNull()

        void dialog.prompt('Folder name', 'Acme')

        expect(dialog.current.value?.action).toBeNull()
    })

    it('closes the message before it runs the action, and runs it once', async () => {
        const open_during: boolean[] = []

        const run = vi.fn<() => void>(() => {
            open_during.push(dialog.current.value !== null)
        })

        const pending = dialog.message('Saved.', { action: { label: 'Change email', run } })

        dialog.action_run()

        await expect(pending).resolves.toBeUndefined()

        expect(run).toHaveBeenCalledTimes(1)
        expect(open_during).toEqual([false])
        expect(dialog.current.value).toBeNull()
    })

    it('refuses to run an action while no dialog with one is open', () => {
        expect(() => {
            dialog.action_run()
        }).toThrow('an assertion failed')

        void dialog.confirm('Delete this?')

        expect(() => {
            dialog.action_run()
        }).toThrow('an assertion failed')

        expect(dialog.current.value?.message).toBe('Delete this?')
    })
})
