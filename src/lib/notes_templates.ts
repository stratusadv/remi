import { AssertionError, assert } from './assert'
import { text_truncate } from './text'


export const TEMPLATE_COUNT_MAX = 256
export const TEMPLATE_NAME_CHARS_MAX = 120

const NAME_COPY_ORDINAL_MAX = TEMPLATE_COUNT_MAX + 2
const NAME_COPY_SUFFIX = ' copy'
const PATTERN_NAME_COPY = / copy(?: [1-9]\d*)?$/iu


export function template_name_copy(name: string, names: readonly string[]): string {
    assert(name.trim().length > 0)
    assert(names.length <= TEMPLATE_COUNT_MAX)

    const base = name.trim().replace(PATTERN_NAME_COPY, '').trimEnd()
    const taken = new Set([name, ...names].map(template_name_key))

    assert(base.length > 0)
    assert(taken.size < NAME_COPY_ORDINAL_MAX)

    for (let ordinal = 1; ordinal <= NAME_COPY_ORDINAL_MAX; ordinal += 1) {
        const copy = template_name_numbered(base, ordinal)

        if (!taken.has(template_name_key(copy))) return copy
    }

    throw new AssertionError(`no copy of "${name}" has a free name`)
}

function template_name_key(name: string): string {
    assert(typeof name === 'string')

    const key = name.trim().toLowerCase()

    assert(key === key.trim())

    return key
}

function template_name_numbered(base: string, ordinal: number): string {
    assert(base.length > 0)
    assert(Number.isSafeInteger(ordinal))
    assert(ordinal >= 1)

    const suffix = ordinal === 1 ? NAME_COPY_SUFFIX : `${NAME_COPY_SUFFIX} ${String(ordinal)}`
    const prefix = text_truncate(base, TEMPLATE_NAME_CHARS_MAX - suffix.length).trimEnd()
    const name = `${prefix}${suffix}`

    assert(prefix.length > 0)
    assert(name.length <= TEMPLATE_NAME_CHARS_MAX)

    return name
}
