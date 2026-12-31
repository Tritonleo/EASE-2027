// No workflow or client action entrypoints. Observe only a local pre-call failure.
import {strict as assert} from 'assert'
import * as github from '@actions/github'
import target from './lib/environment'

const perm = (process as any).permission
for (const key of ['net', 'fs.write', 'child', 'worker', 'addons', 'ffi']) {
    assert.strictEqual(perm.has(key), false)
}
assert.strictEqual(process.env.GITHUB_REPOSITORY, undefined)
assert.strictEqual(process.env.GITHUB_EVENT_PATH, undefined)
assert.strictEqual(github.context.payload.repository, undefined)
const fixture = process.argv[2]
assert(fixture === 'missing' || fixture === 'empty')
let expected = ''
try {
    void github.context.repo
} catch (e) {
    if (e instanceof Error) expected = e.message
}
assert(/^context\.repo requires a GITHUB_REPOSITORY/.test(expected))
assert.throws(() => github.context.repo, (e: unknown) => e instanceof Error && e.message === expected)

function observe(branch: string, value: unknown): void {
    const isErr = value instanceof Error
    console.log('OBS ' + JSON.stringify({
        fixture, expected, branch, kind: isErr ? 'Error' : typeof value,
        message: value instanceof Error ? value.message : '',
        frames: value instanceof Error ? (value.stack || '').split('\n').slice(1, 4).map(x =>
            x.trim().split(' (')[0]) : []
    }))
}
// The prechecked getter is evaluated inside the original try before invocation.
target(fixture === 'empty' ? '' : 'offline-only', 'SAMPLE-0').then(
    (n: number) => observe('fulfilled', n),
    (e: unknown) => observe('rejected', e)
)
