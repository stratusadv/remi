<script setup lang="ts">
import { computed, ref } from 'vue'
import { assert } from '../lib/assert'
import { email_suggestion } from '../lib/email_suggestion'
import ClearableInput from './clearable_input.vue'


interface EmailFieldProps {
    id?: string | undefined
    placeholder?: string
}

const properties = withDefaults(defineProps<EmailFieldProps>(), { id: undefined, placeholder: '' })
const KEY_INHERIT_ATTRIBUTES = 'inheritAttrs'

defineOptions({ [KEY_INHERIT_ATTRIBUTES]: false })

defineSlots<{ default?: () => unknown }>()

const model = defineModel<string>({ required: true })
const focused = ref(false)
const suggestion = computed(() => email_suggestion(model.value, focused.value))


function suggestion_take(): void {
    const suggested = suggestion.value

    assert(suggested !== null)
    assert(suggested !== model.value)

    model.value = suggested
}
</script>

<template>
    <span class="email-field">
        <ClearableInput
            :id="properties.id"
            v-model="model"
            v-bind="$attrs"
            :placeholder="properties.placeholder"
            type="email"
            spellcheck="false"
            autocomplete="email"
            @blur="focused = false"
            @focus="focused = true"
        />
        <span class="field-line email-suggestion" aria-live="polite">
            <template v-if="suggestion === null">
                <slot />
            </template>
            <template v-else>
                Did you mean
                <button type="button" class="link-button" @click="suggestion_take">
                    {{ suggestion }}
                </button>?
            </template>
        </span>
    </span>
</template>

<style scoped>
.email-field {
    display: grid;
    flex: 1 1 auto;
    min-width: 0;
}
</style>
