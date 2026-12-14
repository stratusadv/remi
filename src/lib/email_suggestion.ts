import { assert } from './assert'


interface DistanceEditPair {
    distance_max: number
    source: string
    target: string
}

const DISTANCE_LONG_MAX = 2
const DISTANCE_SHORT_MAX = 1
const DOMAIN_LENGTH_MAX = 64
const DOMAIN_SHORT_LENGTH_MAX = 7
const TOP_LEVEL_LENGTH_MIN = 2

export const EMAIL_DOMAINS: readonly string[] = Object.freeze([
    'gmail.com',
    'hotmail.com',
    'hotmail.ca',
    'outlook.com',
    'yahoo.com',
    'yahoo.ca',
    'icloud.com',
    'live.com',
    'live.ca',
    'msn.com',
    'me.com',
    'mac.com',
    'aol.com',
    'shaw.ca',
    'telus.net',
    'telusplanet.net',
    'rogers.com',
    'sympatico.ca',
    'bell.net',
    'videotron.ca',
    'cogeco.ca',
    'eastlink.ca',
    'sasktel.net',
    'mts.net',
    'protonmail.com',
    'proton.me',
    'gmx.com',
    'mail.com',
    'email.com',
    'ymail.com',
])

const TOP_LEVEL_COM_TYPOS: readonly string[] = Object.freeze([
    'cmo',
    'comm',
    'con',
    'ocm',
    'vom',
    'xom',
])


export function email_suggestion(email: string, typing: boolean): string | null {
    assert(typeof email === 'string')
    assert(typeof typing === 'boolean')

    const at = email.lastIndexOf('@')

    if (at < 0) return null

    const local = email.slice(0, at).trim()
    const domain = email.slice(at + 1).trim().toLowerCase()

    if (local === '') return null
    if (domain === '') return null
    if (domain.length > DOMAIN_LENGTH_MAX) return null
    if (EMAIL_DOMAINS.includes(domain)) return null

    const suggested = typing ? domain_suggested_typing(domain) : domain_suggested(domain)

    if (suggested === null) return null

    assert(suggested !== domain)

    return `${local}@${suggested}`
}

function cell(table: Uint8Array, index: number): number {
    assert(index >= 0)
    assert(index < table.length)

    const value = table[index]

    assert(value !== undefined)

    return value
}

function distance_allowed(known: string): number {
    assert(known.includes('.'))

    return known.length <= DOMAIN_SHORT_LENGTH_MAX ? DISTANCE_SHORT_MAX : DISTANCE_LONG_MAX
}

function distance_edit(pair: DistanceEditPair): number {
    assert(pair.source.length <= DOMAIN_LENGTH_MAX)
    assert(pair.target.length <= DOMAIN_LENGTH_MAX)
    assert(pair.distance_max >= 0)
    assert(pair.distance_max < DOMAIN_LENGTH_MAX)

    const { distance_max, source, target } = pair
    const width = target.length + 1
    const table = new Uint8Array((source.length + 1) * width)
    const distance_over = distance_max + 1

    for (let row = 0; row <= source.length; row += 1) table[row * width] = row
    for (let column = 0; column <= target.length; column += 1) table[column] = column

    for (let row = 1; row <= source.length; row += 1) {
        let row_min = cell(table, row * width)

        for (let column = 1; column <= target.length; column += 1) {
            const here = row * width + column
            const kept = source.charCodeAt(row - 1) === target.charCodeAt(column - 1)

            const swapped = row > 1
                && column > 1
                && source.charCodeAt(row - 1) === target.charCodeAt(column - 2)
                && source.charCodeAt(row - 2) === target.charCodeAt(column - 1)

            const substitution = cell(table, here - width - 1) + (kept ? 0 : 1)
            const deletion = cell(table, here - width) + 1
            const insertion = cell(table, here - 1) + 1
            const transposition = swapped ? cell(table, here - 2 * width - 2) + 1 : Infinity

            const value = Math.min(substitution, deletion, insertion, transposition)

            table[here] = value
            row_min = Math.min(row_min, value)
        }

        if (row_min > distance_max) return distance_over
    }

    const distance = Math.min(cell(table, source.length * width + target.length), distance_over)

    assert(distance >= Math.min(Math.abs(source.length - target.length), distance_over))
    assert(distance <= Math.max(source.length, target.length))

    return distance
}

function domain_nearest(domain: string): string | null {
    assert(domain.length > 0)
    assert(!EMAIL_DOMAINS.includes(domain))

    let nearest: string | null = null
    let nearest_distance = Infinity

    for (const known of EMAIL_DOMAINS) {
        const distance_max = Math.min(distance_allowed(known), nearest_distance - 1)

        if (distance_max < 0) continue
        if (Math.abs(known.length - domain.length) > distance_max) continue

        const distance = distance_edit({ distance_max, source: domain, target: known })

        if (distance <= distance_max) {
            nearest = known
            nearest_distance = distance
        }
    }

    if (nearest !== null) assert(nearest_distance <= distance_allowed(nearest))

    return nearest
}

function domain_suggested(domain: string): string | null {
    assert(domain.length > 0)
    assert(domain.length <= DOMAIN_LENGTH_MAX)

    const nearest = domain_nearest(domain)

    if (nearest !== null) return nearest

    const completed = EMAIL_DOMAINS.find((known) => known.startsWith(`${domain}.`))

    if (completed !== undefined) return completed

    return domain_top_level_fixed(domain)
}

function domain_suggested_typing(domain: string): string | null {
    assert(domain.length > 0)
    assert(domain.length <= DOMAIN_LENGTH_MAX)

    if (domain_unsettled(domain)) return null

    return domain_nearest(domain)
}

function domain_top_level_fixed(domain: string): string | null {
    assert(domain.length > 0)

    const dot = domain.lastIndexOf('.')

    if (dot <= 0) return null
    if (!TOP_LEVEL_COM_TYPOS.includes(domain.slice(dot + 1))) return null

    return `${domain.slice(0, dot)}.com`
}

function domain_unsettled(domain: string): boolean {
    assert(domain.length > 0)

    const dot = domain.lastIndexOf('.')

    if (dot < 0) return true
    if (domain.length - dot - 1 < TOP_LEVEL_LENGTH_MIN) return true

    return EMAIL_DOMAINS.some((known) => known.startsWith(domain))
}
