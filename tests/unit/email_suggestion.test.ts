import { describe, expect, it } from 'vitest'
import { assert } from '../../src/lib/assert'
import { EMAIL_DOMAINS, email_suggestion } from '../../src/lib/email_suggestion'


const ADDRESS_LENGTH_MAX = 254
const ALPHABET = 'abcdefghijklmnopqrstuvwxyz.-'
const LOCAL = 'Avery.Quinn+remi'
const TYPO_COUNT_MIN = 10_000

const ADDRESSES_UNKNOWN = Object.freeze([
    'avery@acme.com',
    'avery@bell.ca',
    'avery@example.com',
    'avery@gov.ab.ca',
    'avery@mybusiness.consulting',
    'avery@shaw.com',
    'avery@stratus.ca',
    'avery@telus.com',
    'avery@ucalgary.ca',
])

const ADDRESSES_UNSPLIT = Object.freeze([
    '',
    ' ',
    'avery',
    'avery@',
    'avery@ ',
    '@gmial.com',
    ' @gmial.com',
    `avery@${'g'.repeat(61)}.com`,
])

const TYPOS = Object.freeze([
    ['avery@gmial.com', 'avery@gmail.com'],
    ['avery@hotmial.com', 'avery@hotmail.com'],
    ['avery@yahoo.con', 'avery@yahoo.com'],
    ['avery@shaw.cs', 'avery@shaw.ca'],
    ['avery@gamil.com', 'avery@gmail.com'],
    ['avery@gmail.co', 'avery@gmail.com'],
    ['avery@hotmail.co', 'avery@hotmail.com'],
    ['avery@telus.ner', 'avery@telus.net'],
    ['avery@telusplanet.nte', 'avery@telusplanet.net'],
    ['avery@sympatico.com', 'avery@sympatico.ca'],
    ['avery@rogers.ca', 'avery@rogers.com'],
    ['avery@bell.ner', 'avery@bell.net'],
    ['avery@videotron.com', 'avery@videotron.ca'],
    ['avery@gmail', 'avery@gmail.com'],
    ['avery@mybusiness.con', 'avery@mybusiness.com'],
    [' Avery@GMIAL.COM ', 'Avery@gmail.com'],
    ['first@last@gmial.com', 'first@last@gmail.com'],
])


function domain_of(email: string): string {
    assert(email.length <= ADDRESS_LENGTH_MAX)

    const at = email.lastIndexOf('@')

    assert(at > 0, `${email} has no local part`)

    return email.slice(at + 1)
}

function edits_single(word: string): Set<string> {
    assert(word.length > 0)
    assert(word.length <= 64)

    const edits = new Set<string>()

    for (let index = 0; index <= word.length; index += 1) {
        const before = word.slice(0, index)
        const after = word.slice(index)

        edits.add(`${before}${after.slice(1)}`)
        edits.add(`${before}${after.slice(1, 2)}${after.slice(0, 1)}${after.slice(2)}`)

        for (const letter of ALPHABET) {
            edits.add(`${before}${letter}${after}`)
            edits.add(`${before}${letter}${after.slice(1)}`)
        }
    }

    const removed = edits.delete(word)

    assert(removed)

    return edits
}

function local_of(email: string): string {
    assert(email.length <= ADDRESS_LENGTH_MAX)

    const at = email.lastIndexOf('@')

    assert(at > 0, `${email} has no local part`)

    return email.slice(0, at)
}

describe('email_suggestion on the typos people make', () => {
    it.each(TYPOS)('suggests the address %s was meant to be', (typed, meant) => {
        expect(email_suggestion(typed, false)).toBe(meant)
        expect(email_suggestion(meant, false)).toBeNull()
        expect(email_suggestion(meant, true)).toBeNull()
    })

    it('leaves every known domain alone in any case and with space around it', () => {
        for (const known of EMAIL_DOMAINS) {
            for (const typing of [false, true]) {
                expect(email_suggestion(`avery@${known}`, typing)).toBeNull()
                expect(email_suggestion(` Avery@${known.toUpperCase()} `, typing)).toBeNull()
            }
        }
    })

    it('leaves an address on a domain no one would mistype into a provider alone', () => {
        for (const address of ADDRESSES_UNKNOWN) {
            expect(email_suggestion(address, false)).toBeNull()
            expect(email_suggestion(address, true)).toBeNull()
        }
    })

    it('suggests nothing for text that is not yet a local part and a domain', () => {
        for (const address of ADDRESSES_UNSPLIT) {
            expect(email_suggestion(address, false)).toBeNull()
            expect(email_suggestion(address, true)).toBeNull()
        }
    })
})

describe('email_suggestion on every one-character typo of a known domain', () => {
    it('suggests a known domain one edit away and keeps the local part as typed', () => {
        const edits_of = new Map(EMAIL_DOMAINS.map((known) => [known, edits_single(known)]))
        const typos = [...new Set([...edits_of.values()].flatMap((edits) => [...edits]))]
        const typos_unknown = typos.filter((typo) => !EMAIL_DOMAINS.includes(typo))

        const misses = typos_unknown.filter((typo) => {
            const suggested = email_suggestion(`${LOCAL}@${typo}`, false)

            if (suggested === null) return true
            if (local_of(suggested) !== LOCAL) return true

            return edits_of.get(domain_of(suggested))?.has(typo) !== true
        })

        expect(typos_unknown.length).toBeGreaterThan(TYPO_COUNT_MIN)
        expect(misses).toEqual([])
    })
})

describe('email_suggestion while the address is being typed', () => {
    it('waits on every domain typed so far that could still become a known one', () => {
        for (const known of EMAIL_DOMAINS) {
            for (let length = 1; length < known.length; length += 1) {
                expect(email_suggestion(`avery@${known.slice(0, length)}`, true)).toBeNull()
            }
        }
    })

    it('shows only a suggestion it would also show once the field is left', () => {
        const typos = new Set(EMAIL_DOMAINS.flatMap((known) => [...edits_single(known)]))

        const disagreements = [...typos].filter((typo) => {
            const typing = email_suggestion(`avery@${typo}`, true)

            if (typing === null) return false

            return typing !== email_suggestion(`avery@${typo}`, false)
        })

        expect(typos.size).toBeGreaterThan(TYPO_COUNT_MIN)
        expect(disagreements).toEqual([])
    })

    it('shows a misspelled provider at once and a missing ending once the field is left', () => {
        expect(email_suggestion('avery@gmial.com', true)).toBe('avery@gmail.com')
        expect(email_suggestion('avery@gmail.co', true)).toBeNull()
        expect(email_suggestion('avery@gmail', true)).toBeNull()
        expect(email_suggestion('avery@mybusiness.con', true)).toBeNull()
        expect(email_suggestion('avery@gmail.co', false)).toBe('avery@gmail.com')
        expect(email_suggestion('avery@gmail', false)).toBe('avery@gmail.com')
        expect(email_suggestion('avery@mybusiness.con', false)).toBe('avery@mybusiness.com')
    })
})
