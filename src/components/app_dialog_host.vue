<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, useTemplateRef, watch } from 'vue'
import { use_context_menu } from '../composables/use_context_menu'
import { use_dialog } from '../composables/use_dialog'
import { use_modal } from '../composables/use_modal'
import { assert } from '../lib/assert'
import { transition_leave_inert } from '../lib/transition'


const { current, input, close, action_run } = use_dialog()
const { menu } = use_context_menu()
const input_element = useTemplateRef<HTMLInputElement>('input_element')
const covered = use_modal('host', () => current.value !== null)


function button_targeted(event: KeyboardEvent): boolean {
    assert(event.type === 'keydown')

    const target = event.target

    if (!(target instanceof HTMLButtonElement)) return false

    return target.closest('.app-dialog') !== null
}

function input_focus(): void {
    const field = input_element.value

    if (field === null) return

    assert(field.isConnected)

    field.focus()
    field.select()

    assert(field.selectionStart === 0)
    assert(field.selectionEnd === field.value.length)
}


function on_backdrop_press(event: MouseEvent): void {
    assert(event.button === 0)
    assert(event.target === event.currentTarget)

    if (current.value === null) return

    close(false)
}

function on_keydown(event: KeyboardEvent): void {
    assert(event.type === 'keydown')

    if (current.value === null) return
    if (menu.value !== null) return
    if (event.isComposing) return

    if (event.key === 'Escape') {
        event.preventDefault()
        event.stopPropagation()
        close(false)

        return
    }

    if (event.key !== 'Enter') return

    event.stopPropagation()

    if (button_targeted(event)) return

    event.preventDefault()
    close(true)
}

onMounted(() => {
    window.addEventListener('keydown', on_keydown, true)
})

onBeforeUnmount(() => {
    window.removeEventListener('keydown', on_keydown, true)
})

watch(current, (next) => {
    assert(next === current.value)

    if (typeof document === 'undefined') return

    document.body.style.overflow = next === null ? '' : 'hidden'

    if (next?.input_shown !== true) return

    void nextTick(input_focus)
})
</script>

<template>
    <Teleport to="body">
        <Transition name="app-dialog" @before-leave="transition_leave_inert">
            <div
                v-if="current"
                class="app-dialog-backdrop app-dialog-host"
                role="dialog"
                aria-modal="true"
                :inert="covered"
                @mousedown.left.self.prevent="on_backdrop_press"
            >
                <div
                    class="app-dialog"
                    :data-kind="current.kind"
                    role="document"
                >
                    <button
                        type="button"
                        class="app-dialog-close"
                        aria-label="Close"
                        title="Close"
                        @click="close(false)"
                    >
                        <svg
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            stroke-width="1.75"
                            stroke-linecap="round"
                            aria-hidden="true"
                        >
                            <path d="M6 6l12 12" />
                            <path d="M18 6L6 18" />
                        </svg>
                    </button>
                    <div class="app-dialog-icon">
                        <svg
                            v-if="current.kind === 'warning'"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            stroke-width="1.6"
                            stroke-linecap="round"
                            stroke-linejoin="round"
                            aria-hidden="true"
                        >
                            <path d="M12 9v4" />
                            <path d="M12 17h.01" />
                            <path
                                d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3
                                   L13.71 3.86a2 2 0 0 0-3.42 0Z"
                            />
                        </svg>
                        <svg
                            v-else-if="current.kind === 'error'"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            stroke-width="1.6"
                            stroke-linecap="round"
                            stroke-linejoin="round"
                            aria-hidden="true"
                        >
                            <circle cx="12" cy="12" r="9" />
                            <path d="M15 9l-6 6" />
                            <path d="M9 9l6 6" />
                        </svg>
                        <svg
                            v-else-if="current.kind === 'success'"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            stroke-width="1.8"
                            stroke-linecap="round"
                            stroke-linejoin="round"
                            aria-hidden="true"
                        >
                            <path d="M5 12.5l4.5 4.5L19 7.5" />
                        </svg>
                        <svg
                            v-else
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            stroke-width="1.6"
                            stroke-linecap="round"
                            stroke-linejoin="round"
                            aria-hidden="true"
                        >
                            <circle cx="12" cy="12" r="9" />
                            <path d="M12 8h.01" />
                            <path d="M11 12h1v4h1" />
                        </svg>
                    </div>
                    <h3 class="app-dialog-title">{{ current.title }}</h3>
                    <p class="app-dialog-message">{{ current.message }}</p>
                    <input
                        v-if="current.input_shown"
                        ref="input_element"
                        v-model="input"
                        class="input app-dialog-input"
                        type="text"
                        autocomplete="off"
                        spellcheck="false"
                        :aria-label="current.message"
                    >
                    <div class="app-dialog-actions">
                        <button
                            v-if="current.action"
                            type="button"
                            class="btn-default"
                            @click="action_run"
                        >
                            {{ current.action.label }}
                        </button>
                        <button
                            v-if="current.cancel_label"
                            type="button"
                            class="btn-default"
                            @click="close(false)"
                        >
                            {{ current.cancel_label }}
                        </button>
                        <button
                            type="button"
                            :class="current.danger ? 'btn-danger' : 'btn-primary'"
                            @click="close(true)"
                        >
                            {{ current.ok_label }}
                        </button>
                    </div>
                </div>
            </div>
        </Transition>
    </Teleport>
</template>
