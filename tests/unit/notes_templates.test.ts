import { describe, expect, it } from 'vitest'
import { AssertionError, assert } from '../../src/lib/assert'
import {
    TEMPLATE_COUNT_MAX,
    TEMPLATE_NAME_CHARS_MAX,
    template_name_copy,
} from '../../src/lib/notes_templates'


const NAME_LONG = 'n'.repeat(TEMPLATE_NAME_CHARS_MAX)
const NAMES_SEEDED = Object.freeze(['Meeting notes', 'Quick summary', 'Company procedure'])
const SOURCE_STRIDE = 7


function key_of(name: string): string {
    assert(typeof name === 'string')

    const key = name.trim().toLowerCase()

    assert(key.length <= name.length)

    return key
}

function names_filled(first: string): string[] {
    assert(first.trim().length > 0)

    const names = [first]

    for (let index = 1; index < TEMPLATE_COUNT_MAX; index += 1) {
        const source = names[(index * SOURCE_STRIDE) % names.length] ?? first
        const copy = template_name_copy(source, names)

        expect(names.map(key_of)).not.toContain(key_of(copy))
        expect(Array.from(copy).length).toBeLessThanOrEqual(TEMPLATE_NAME_CHARS_MAX)

        names.push(copy)
    }

    assert(names.length === TEMPLATE_COUNT_MAX)

    return names
}

describe('template_name_copy', () => {
    it('adds copy to the name of a template', () => {
        expect(template_name_copy('Meeting notes', NAMES_SEEDED)).toBe('Meeting notes copy')
    })

    it('numbers the copy past the copies already made', () => {
        const names = [...NAMES_SEEDED, 'Meeting notes copy', 'Meeting notes copy 2']

        expect(template_name_copy('Meeting notes', names)).toBe('Meeting notes copy 3')
    })

    it('numbers a copy of a copy instead of adding copy again', () => {
        const names = [...NAMES_SEEDED, 'Meeting notes copy', 'Meeting notes copy 2']

        expect(template_name_copy('Meeting notes copy', names)).toBe('Meeting notes copy 3')
        expect(template_name_copy('Meeting notes Copy 2', names)).toBe('Meeting notes copy 3')
        expect(template_name_copy('Hard copy', ['Hard copy'])).toBe('Hard copy 2')
    })

    it('counts a name as taken whatever its case or surrounding spaces', () => {
        expect(template_name_copy(' Retro ', ['Retro', ' retro COPY '])).toBe('Retro copy 2')
    })

    it('never gives the copy the name of the template it copies', () => {
        expect(template_name_copy('Retro copy', [])).toBe('Retro copy 2')
    })

    it('shortens a long name so the copy fits the name limit', () => {
        const copy_first = `${'n'.repeat(TEMPLATE_NAME_CHARS_MAX - 5)} copy`
        const copy_second = `${'n'.repeat(TEMPLATE_NAME_CHARS_MAX - 7)} copy 2`

        expect(template_name_copy(NAME_LONG, [NAME_LONG])).toBe(copy_first)
        expect(template_name_copy(NAME_LONG, [NAME_LONG, copy_first])).toBe(copy_second)
        expect(copy_first).toHaveLength(TEMPLATE_NAME_CHARS_MAX)
    })

    it('shortens a long name between characters, never inside one', () => {
        const prefix = 'a'.repeat(TEMPLATE_NAME_CHARS_MAX - 6)
        const name = `${prefix}${'\u{1F399}'.repeat(3)}`
        const copy = template_name_copy(name, [name])

        expect(name).toHaveLength(TEMPLATE_NAME_CHARS_MAX)
        expect(copy).toBe(`${prefix} copy`)
        expect(new TextDecoder().decode(new TextEncoder().encode(copy))).toBe(copy)
    })

    it('gives every template in a full list a name of its own', () => {
        const firsts = ['Notes', NAME_LONG, 'Hard copy', `${'b'.repeat(110)}\u{1F399}copy`]

        for (const first of firsts) {
            const names = names_filled(first)

            expect(new Set(names.map(key_of)).size).toBe(TEMPLATE_COUNT_MAX)
        }
    })

    it('refuses a blank name and a list over the template limit', () => {
        const names_over = Array.from({ length: TEMPLATE_COUNT_MAX + 1 }, (unused, index) => {
            assert(unused === undefined)

            return `Template ${String(index + 1)}`
        })

        expect(() => template_name_copy('  ', [])).toThrow(AssertionError)
        expect(() => template_name_copy('Notes', names_over)).toThrow(AssertionError)
    })
})
