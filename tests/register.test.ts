import { expect, test } from 'claude-code/testing'

const WORK = {
  dir: '/p/.pia/work/002-borescope-reborn', id: '002-borescope-reborn', kind: 'repo',
  title: 'Rebuild Borescope', phase: 'test', round: 3, mode: 'in-the-loop', lead_session: 'S1',
  now: { doing: 'implementer-002-3-1 building round 3', updated: '2026-10-17 12:00' },
  agents: [{ name: 'implementer-002-3-1', doing: 'step 2', updated: '2026-10-17 12:00' }],
}
const STATUS = { holdingAwake: true, installed: true, lidClosed: true, battery: 62, onAC: false, network: 'hotspot' }

// Everything the mod reaches outside itself, answered as a lead session of work 002 would see it.
function world(on: Parameters<Parameters<typeof test>[1] extends infer B ? B extends (...a: infer A) => unknown ? (...a: A) => unknown : never : never>[1], session = 'S1', extra: object = {}) {
  on('session.id', async () => ({ value: session }))
  on('session.cwd', async () => ({ value: '/p' }))
  on('session.surfaces', async () => ({ value: ['terminal'] }))
  on('env.get', async () => ({ value: '/Users/someone' }))
  on('store.get', async () => ({ value: undefined }))
  on('store.set', async () => ({ value: undefined }))
  on('fs.exists', async () => ({ value: true }))
  on('clock.every', async () => ({ value: { id: 't' } }))
  on('clock.now', async () => ({ value: Date.now() }))
  on('command.run', async (_$: unknown, e: { command: string; args: string }) => {
    renamed.push(`${e.command} ${e.args}`)
    return { text: '' }
  })
  on('session.start', async () => ({ cwd: '/p' }))
  on('fs.read', async (_$: unknown, e: { path: string }) => {
    if (e.path.endsWith('status.json')) return { value: JSON.stringify(STATUS) }
    if (e.path.endsWith('config.json')) return { value: '{"language":"es"}' }
    throw new Error('no such file')
  })
  on('process.run', async () => ({ value: { exitCode: 0, stdout: JSON.stringify({ ...WORK, ...extra }) + '\n', stderr: '' } }))
  on('agent.list', async () => ({
    value: [{ id: 'a1', teammateId: 'implementer-002-3-1@pia', status: 'running', description: '', type: 'teammate' }],
  }))
}

const renamed: string[] = []

const BAND = {
  component: 'AbovePrompt' as const,
  props: { hasSurvey: false, isWorking: true, maxRows: 20, bodyColumns: 100 } as never,
}

test('a /pia: command typed inside a message reaches Claude as context', async ($, on) => {
  world(on as never)
  let context: readonly string[] | undefined
  on('prompt.submit', async (_$, e) => {
    context = e.context
    return { text: e.text }
  })
  await $.prompt.submit({ text: 'va, buenas noches /pia:out-of-the-loop' })
  expect((context ?? []).join(' ')).toContain('skills/out-of-the-loop/SKILL.md')
})

test('a message with no /pia: command is left alone', async ($, on) => {
  world(on as never)
  let context: readonly string[] | undefined = ['untouched']
  on('prompt.submit', async (_$, e) => {
    context = e.context
    return { text: e.text }
  })
  await $.prompt.submit({ text: 'el sidebar no guarda su lugar' })
  expect(context ?? []).toEqual([])
})

test('the band shows the work this session leads, its round and the lid-closed hold', async ($, on) => {
  world(on as never)
  on('ui.render', async ($, e) => ($.ui.resolve(e) as unknown as { Box: (p: object) => never }).Box({}))
  await ($ as unknown as { session: { start: (e: object) => Promise<unknown> } }).session.start({ cwd: '/p' })
  await new Promise(resolve => (globalThis as unknown as { setTimeout: (f: () => void, ms: number) => void }).setTimeout(resolve, 100))
  const ui = await $.ui.mount({ plugin: 'pia', surface: 'terminal', ...BAND })
  expect(await ui.find({ type: 'Text', text: /PIA lead 002/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /ronda 3/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /tapa cerrada/ })).toBeDefined()
  expect(await ui.find({ key: 'owl' })).toBeDefined()
  expect(renamed).toContain('rename PIA lead 002')
  await ui.unmount()
})

const LEDGER = {
  round: 3, total: 15, done: 9, eta_minutes: 35, note: '', installed: null,
  doing: [{ n: 28, title: 'Actividad al 100 % se ve vacía', by: 'implementer-002-3-1', since: '2026-10-17 11:58' }],
  ask: [] as object[],
  items: [
    { n: 26, title: 'El sheet de iOS solo muestra actividades', state: 'done', by: 'implementer-002-3-1' },
    { n: 28, title: 'Actividad al 100 % se ve vacía', state: 'doing', by: 'implementer-002-3-1' },
  ],
}

async function bandWith($: never, on: never, extra: object) {
  world(on, 'S1', extra)
  ;(on as unknown as (n: string, f: (...a: never[]) => unknown) => void)('ui.render', async ($: never, e: never) =>
    (($ as { ui: { resolve: (e: never) => { Box: (p: object) => never } } }).ui.resolve(e)).Box({}))
  await ($ as unknown as { session: { start: (e: object) => Promise<unknown> } }).session.start({ cwd: '/p' })
  await new Promise(resolve => (globalThis as unknown as { setTimeout: (f: () => void, ms: number) => void }).setTimeout(resolve, 100))
  return await ($ as unknown as { ui: { mount: (e: object) => Promise<{ find: (q: object) => Promise<{ text?: string } | undefined>; unmount: () => Promise<void> }> } }).ui.mount({ plugin: 'pia', surface: 'terminal', ...BAND })
}

test('a round in progress shows items done, the time left and what is being done now', async ($, on) => {
  const ui = await bandWith($ as never, on as never, { ledger: LEDGER })
  expect(await ui.find({ type: 'Text', text: /9\/15/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /~35 min/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /28 · Actividad al 100 %/ })).toBeDefined()
  await ui.unmount()
})

test('an installed round says it is the human\'s turn', async ($, on) => {
  const ui = await bandWith($ as never, on as never, { ledger: { ...LEDGER, done: 15, doing: [], installed: { at: '16:13', where: 'iPhone y Android' } } })
  expect(await ui.find({ type: 'Text', text: /TE TOCA/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /iPhone y Android/ })).toBeDefined()
  await ui.unmount()
})

test('an item waiting on the human comes first', async ($, on) => {
  const ui = await bandWith($ as never, on as never, { ledger: { ...LEDGER, ask: [{ n: 38, title: 'chip +', question: '¿también en notas de voz?', since: '2026-10-17 15:02' }] } })
  expect(await ui.find({ type: 'Text', text: /TE NECESITO/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /también en notas de voz/ })).toBeDefined()
  await ui.unmount()
})

test('a problem an agent reported is shown in words, newest first', async ($, on) => {
  const ui = await bandWith($ as never, on as never, {
    ledger: LEDGER,
    problems: [
      { n: 2, what: 'Expo token refused by eas build', count: 3, since: '2026-10-17 15:10' },
      { n: 1, what: 'api/.env.test missing', count: 1, since: '2026-10-17 14:00' },
    ],
  })
  expect(await ui.find({ type: 'Text', text: /PROBLEMA/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /Expo token refused/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /×3 · y 1 más/ })).toBeDefined()
  await ui.unmount()
})

test('a paused work says so and how to resume it', async ($, on) => {
  const ui = await bandWith($ as never, on as never, { paused: '2026-10-17 17:40', ledger: LEDGER })
  expect(await ui.find({ type: 'Text', text: /EN PAUSA desde 17:40/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /\/pia:continue/ })).toBeDefined()
  await ui.unmount()
})

test('a /pia: command inside pasted text, a quote or an agent report is ignored', async ($, on) => {
  world(on as never)
  const seen: (readonly string[])[] = []
  on('prompt.submit', async (_$, e) => {
    seen.push(e.context ?? [])
    return { text: e.text }
  })
  const submit = (text: string) => ($ as unknown as { prompt: { submit: (e: object) => Promise<unknown> } }).prompt.submit({ text })
  await submit('mira esto <pasted_content id="1">ya /pia:out-of-the-loop y luego /pia:continue</pasted_content id="1">')
  await submit('el agente dijo: "/pia:out-of-the-loop y luego luego /pia:continue"')
  await submit('<task-notification>he said /pia:out-of-the-loop</task-notification>')
  await submit('> /pia:out-of-the-loop\nque opinas de eso')
  for (const c of seen) expect(c.join(' ')).not.toContain('SKILL.md')
})

test('no band in a session that leads no work', async ($, on) => {
  world(on as never, 'someone-else')
  on('ui.render', async ($, e) => ($.ui.resolve(e) as { Box: (p: object) => never }).Box({}))
  const ui = await $.ui.mount({ plugin: 'pia', surface: 'terminal', ...BAND })
  await new Promise(resolve => setTimeout(resolve, 100))
  expect(await ui.find({ type: 'Text', text: /PIA lead/ })).toBeUndefined()
  await ui.unmount()
})

test('the round pane lists every item with its state', async ($, on) => {
  world(on as never, 'S1', { ledger: LEDGER })
  on('ui.render', async ($, e) => ($.ui.resolve(e) as unknown as { Box: (p: object) => never }).Box({}))
  await ($ as unknown as { session: { start: (e: object) => Promise<unknown> } }).session.start({ cwd: '/p' })
  await new Promise(resolve => (globalThis as unknown as { setTimeout: (f: () => void, ms: number) => void }).setTimeout(resolve, 100))
  const ui = await ($ as unknown as { ui: { mount: (e: object) => Promise<{ find: (q: object) => Promise<{ text?: string } | undefined>; unmount: () => Promise<void> }> } }).ui.mount({
    plugin: 'pia', surface: 'terminal', component: 'Pane', requestId: 'pia-round',
    props: { title: 'Ronda 3', isFocused: false, bodyColumns: 40, placement: 'dock', scroll: { offset: 0, bodyRows: 20 }, view: {} },
  })
  expect(await ui.find({ type: 'Text', text: /Ronda 3 · 9\/15/ })).toBeDefined()
  expect((await ui.find({ type: 'Text', text: /26 El sheet de iOS/ }))?.text).toContain('✓')
  expect((await ui.find({ type: 'Text', text: /28 Actividad al 100/ }))?.text).toContain('◐')
  await ui.unmount()
})
