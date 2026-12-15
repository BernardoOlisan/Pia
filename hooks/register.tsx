import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, RenderChildren } from 'claude-code'

import type { AwakeView, BandWork, Ledger, Mate } from '../types'

// PIA's mod: what a lead session shows and watches, inside Claude Code.
//
// - The band above the prompt, in a PIA lead session: the owl, then three lines per work it leads —
//   the work, round and mode; how far the round is (items done, the rough time left, "ready to test",
//   "I need you", "paused"); and what is being done right now. The human used to ask "¿cómo va?" for that.
// - The round's list in a pane beside the chat, opened from the band's button.
// - A watchdog: an implementer or helper whose own session files show no activity for 20 minutes is
//   reported to the lead, who checks before calling it stuck. Quiet while the work is paused.
// - Problems an agent reported (problem.py: a refused credential, a missing file, a tool failing
//   silently) as one line under the work, so they are seen without opening any file.
// - `/pia:x` typed inside a message ("buenas noches /pia:out-of-the-loop") runs that command too — only
//   when the human typed it, not when it sits in pasted text, a quote or an agent's report.

const works = atom({ plugin: 'pia', key: 'works' } as const, [] as BandWork[], { shape: 'works-2' })
const awake = atom({ plugin: 'pia', key: 'awake' } as const, null as AwakeView | null)
const mates = atom({ plugin: 'pia', key: 'mates' } as const, [] as Mate[])
const collapsed = atom({ plugin: 'pia', key: 'collapsed' } as const, false)
const spanish = atom({ plugin: 'pia', key: 'spanish' } as const, false)
const roundOpen = atom({ plugin: 'pia', key: 'roundOpen' } as const, false)

const PANE = 'pia-round'

// The README's owl, drawn by hand at 8×8: ears, amber eyes with their pupils, the beak, the light belly,
// the wing line and the feet. Painted with cell backgrounds only, two cells per pixel so each one is
// square: Apple Terminal draws block characters like ▀ from the font, a hair short of the cell, and
// every row of them showed a seam. The outline is lighter than the README's so it reads on a dark
// terminal.
const OWL = [
  'DD....DD',
  'DBBBBBBD',
  'BEEBBEEB',
  'BEPBBPEB',
  'BBBKKBBB',
  'BLLLLLLB',
  'BWLLLLWB',
  '.K....K.',
]
const PALETTE: Record<string, number> = {
  D: 0x6b6fd6, B: 0x3d3f9e, E: 0xffd166, P: 0x1a1b3a, K: 0xff8c42, L: 0x8d92f0, W: 0x2c2e78,
}
const DEFAULT = 0x01000000
const SPACE = 0x20

function base64(bytes: Uint8Array): string {
  const abc = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
  let out = ''
  for (let i = 0; i < bytes.length; i += 3) {
    const n = ((bytes[i] ?? 0) << 16) | ((bytes[i + 1] ?? 0) << 8) | (bytes[i + 2] ?? 0)
    out += abc.charAt((n >> 18) & 63) + abc.charAt((n >> 12) & 63)
    out += i + 1 < bytes.length ? abc.charAt((n >> 6) & 63) : '='
    out += i + 2 < bytes.length ? abc.charAt(n & 63) : '='
  }
  return out
}

const OWL_COLUMNS = 16
const OWL_ROWS = 8

function owlCells(): string {
  const words = new Uint32Array(OWL_COLUMNS * OWL_ROWS * 3)
  let k = 0
  for (let row = 0; row < OWL_ROWS; row++) {
    for (let col = 0; col < OWL_COLUMNS; col++) {
      const color = PALETTE[OWL[row]?.charAt(Math.floor(col / 2)) ?? '.']
      words[k++] = SPACE
      words[k++] = DEFAULT
      words[k++] = color ?? DEFAULT
    }
  }
  return base64(new Uint8Array(words.buffer))
}
const OWL_CELLS = owlCells()

const WORDS = {
  es: {
    round: 'ronda', working: 'trabajando', idle: 'sin moverse', waiting: 'esperando',
    holding: 'despierto', lid: 'tapa cerrada', canSleep: 'puede dormir', notInstalled: 'tapa cerrada: no instalado',
    charging: 'cargando', battery: 'batería', hotspot: 'hotspot iPhone', wifi: 'Wi-Fi', offline: 'sin red',
    hide: 'Ocultar', show: 'PIA', list: 'Ronda',
    phases: { talk: 'plática', decisions: 'decisiones', 'awaiting-review': 'mapa listo', implement: 'construyendo', test: 'pruebas', work: 'trabajando', done: 'cerrado' } as Record<string, string>,
    yourTurn: 'TE TOCA', needYou: 'TE NECESITO', paused: 'EN PAUSA',
    done: 'hechos', inProgress: 'en curso', toInstall: 'para instalar', installed: 'instalada', at: 'en',
    now: 'Ahora: ', ago: (m: number) => (m < 1 ? 'ahora' : `hace ${fmt(m)}`), asked: 'te pregunté', point: 'Punto',
    others: 'los demás siguen: ', since: 'desde', stillFinishing: (n: number, t: number) => `${t - n} de ${t} agentes detenidos`,
    allStopped: 'todos detenidos', toResume: ' para seguir', step: 'paso', steps: 'pasos',
    empty: 'La ronda todavía no tiene lista.', stalls: (m: number) => `sin actividad ${fmt(m)}`,
    problem: 'PROBLEMA', moreProblems: (n: number) => `y ${n} más`,
  },
  en: {
    round: 'round', working: 'working', idle: 'not moving', waiting: 'waiting',
    holding: 'awake', lid: 'lid closed', canSleep: 'may sleep', notInstalled: 'lid closed: not installed',
    charging: 'charging', battery: 'battery', hotspot: 'iPhone hotspot', wifi: 'Wi-Fi', offline: 'offline',
    hide: 'Hide', show: 'PIA', list: 'Round',
    phases: { talk: 'talk', decisions: 'decisions', 'awaiting-review': 'map ready', implement: 'building', test: 'testing', work: 'working', done: 'closed' } as Record<string, string>,
    yourTurn: 'YOUR TURN', needYou: 'I NEED YOU', paused: 'PAUSED',
    done: 'done', inProgress: 'in progress', toInstall: 'to install', installed: 'installed', at: 'on',
    now: 'Now: ', ago: (m: number) => (m < 1 ? 'just now' : `${fmt(m)} ago`), asked: 'asked you', point: 'Item',
    others: 'the rest goes on: ', since: 'since', stillFinishing: (n: number, t: number) => `${t - n} of ${t} agents stopped`,
    allStopped: 'everyone stopped', toResume: ' to resume', step: 'step', steps: 'steps',
    empty: 'This round has no list yet.', stalls: (m: number) => `no activity for ${fmt(m)}`,
    problem: 'PROBLEM', moreProblems: (n: number) => `and ${n} more`,
  },
}
type Words = typeof WORDS.es

function fmt(minutes: number): string {
  const m = Math.round(minutes)
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60 ? `${m % 60} min` : ''}`.trim()
}

// Seconds of no activity before the watchdog asks the lead to look, and how often it may ask again.
const STALL_MINUTES = 20
const ASK_AGAIN_MINUTES = 60

function minutesSince(stamp: string, now: number): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})/.exec(stamp)
  if (!m) return null
  const [, y, mo, d, h, mi] = m.map(Number) as number[]
  const then = new Date(y ?? 0, (mo ?? 1) - 1, d ?? 1, h ?? 0, mi ?? 0).getTime()
  return (now - then) / 60000
}

function clock(stamp: string): string {
  return /(\d{2}:\d{2})/.exec(stamp)?.[1] ?? stamp
}

function workLabel(w: BandWork): string {
  const number = w.id.split('-')[0]
  return w.kind === 'disposable' ? `PIA disposable ${number}` : `PIA lead ${number}`
}

/** A ten-cell bar for the round's progress; the words beside it carry the number. */
function bar(done: number, total: number): [string, string] {
  const full = total ? Math.round((done / total) * 10) : 0
  return ['▰'.repeat(full), '▱'.repeat(10 - full)]
}

/** The text of a message as the human typed it: without pasted blocks, tagged blocks (an agent's report,
 * a notification), code, quotes or quoted lines — where a "/pia:x" is only being talked about. */
function typedText(text: string): string {
  return text
    .replace(/<pasted_content[^>]*>[\s\S]*?<\/pasted_content[^>]*>/g, ' ')
    .replace(/<([a-zA-Z][\w-]*)[^>]*>[\s\S]*?<\/\1>/g, ' ')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`[^`\n]*`/g, ' ')
    .replace(/"[^"\n]*"|“[^”\n]*”|«[^»\n]*»|„[^“\n]*“/g, ' ')
    .split('\n').filter(line => !line.trimStart().startsWith('>')).join('\n')
}

/** Claude Code's folder for a project: the path with every other character a dash. */
function projectKey(path: string): string {
  return path.replace(/[^A-Za-z0-9]/g, '-')
}

let me = ''
let root = ''
let home = ''
let start = ''
const warned = new Map<string, number>()
let titled = ''

type Dollar = EngineInterface

async function refresh($: Dollar) {
    try {
      const cwd = await $.session.cwd()
      const r = await $.process.run(['python3', `${root}/scripts/works.py`, 'list', cwd], { timeoutMs: 8000 })
      const mine: BandWork[] = []
      for (const line of r.stdout.split('\n')) {
        if (!line.trim()) continue
        const w = JSON.parse(line)
        if (w.lead_session !== me || w.phase === 'done' || !w.phase) continue
        mine.push({
          id: w.id, dir: w.dir, kind: w.kind, title: w.title, phase: w.phase, round: w.round ?? 0,
          mode: w.mode, doing: w.now?.doing ?? '', agents: w.agents ?? [],
          paused: w.paused ?? '', ledger: (w.ledger ?? null) as Ledger | null, steps: w.steps ?? null,
          problems: w.problems ?? [],
        })
      }
      await update($, works, () => mine)

      // A new lead is named the moment its work exists, not at the next prompt (session-title.sh
      // covers starts and resumes). /rename is Claude Code's own; it runs once per name.
      // Only where someone looks at it: under claude -p a command's output replaces the run's result.
      const first = mine[0]
      if (first && titled !== workLabel(first) && (await $.session.surfaces()).length > 0) {
        titled = workLabel(first)
        await $.command.run({ command: 'rename', args: titled }).catch(() => undefined)
      }

      let view: AwakeView | null = null
      if (mine.length) {
        try {
          const s = JSON.parse(await $.fs.read(`${home}/Library/Application Support/PIA/awake/status.json`))
          view = {
            holding: !!s.holdingAwake, installed: !!s.installed, lidClosed: !!s.lidClosed,
            battery: s.battery ?? null, onAC: !!s.onAC, network: s.network ?? '',
          }
        } catch {
          view = null
        }
      }
      await update($, awake, () => view)

      const team = (await $.agent.list())
        .filter((a: { teammateId?: string; status: string }) => a.teammateId && !['completed', 'killed', 'failed'].includes(a.status))
        .map((a: { teammateId?: string; status: string }) => ({ name: (a.teammateId as string).split('@')[0], status: a.status }))
      await update($, mates, () => team)
    } catch {
      // A failed refresh keeps the last picture; the next one tries again.
    }
  }

/** Minutes since a teammate last did anything: its log, or its own session file (every tool call writes it). */
async function quietMinutes($: Dollar, w: BandWork, name: string, now: number): Promise<number | null> {
  const log = w.agents.find(a => a.name === name)
  let quiet = log ? minutesSince(log.updated, now) : null
  try {
    const dir = `${home}/.claude/projects/${projectKey(start)}/${me}/subagents`
    const files = await $.fs.list(dir)
    const own = files.filter(f => f.name.startsWith(`agent-a${name}-`) && f.name.endsWith('.jsonl'))
    for (const f of own) {
      const m = (now - f.mtimeMs) / 60000
      quiet = quiet === null ? m : Math.min(quiet, m)
    }
  } catch {
    // No session files to read: the log alone decides.
  }
  return quiet
}

async function watchdog($: Dollar) {
    const now = await $.clock.now()
    const led = await read($, works)
    const team = await read($, mates)
    for (const w of led) {
      if (w.paused) continue
      if (w.phase !== 'implement' && w.phase !== 'test' && w.phase !== 'work') continue
      for (const mate of team) {
        if (!/^(implementer|helper)-/.test(mate.name)) continue
        const quiet = await quietMinutes($, w, mate.name, now)
        if (quiet === null || quiet < STALL_MINUTES) continue
        const last = warned.get(mate.name) ?? 0
        if (now - last < ASK_AGAIN_MINUTES * 60000) continue
        warned.set(mate.name, now)
        const minutes = Math.round(quiet)
        void $.prompt.submit({
          text: `PIA watchdog: ${mate.name} (work ${w.id}) has done nothing for ${minutes} minutes (no log entry, no tool call; ${mate.status}). `
            + `Look at its log and its processes. If it is waiting on something that will never come, or stuck, replace it with the next attempt (PIA.md → Team) and log "STALLED: …". `
            + `If it is fine, carry on without telling the human.`,
        }).catch(() => {})
      }
    }
  }

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    me = await $.session.id()
    root = $.plugin.root
    home = (await $.env.get('HOME')) ?? ''
    start = await $.session.cwd()
    try {
      const config = JSON.parse(await $.fs.read(`${home}/.pia/config.json`))
      await update($, spanish, () => String(config.language ?? 'en').toLowerCase().startsWith('es'))
    } catch {
      // No config: English, PIA's default.
    }
    const stored = await $.store.get('collapsed')
    if (typeof stored === 'boolean') await update($, collapsed, () => stored)
    void refresh($)
    $.clock.every(5000, () => { void refresh($) })
    $.clock.every(60000, () => { void watchdog($) })
    return next(e)
  })

  // A turn that created or resumed a work: draw it and name the session now, not five seconds later.
  on('turn.complete', async ($, e, next) => {
    await refresh($)
    return next(e)
  })

  // "/pia:x" in the middle of a message: the skill never loads that way, so say it to Claude.
  // Only what the human typed counts: not a message they don't see as typed (an agent's report,
  // a notification), and not a command that sits in pasted text, code or a quote.
  on('prompt.submit', async ($, e, next) => {
    if (e.command || e.isMeta) return next(e)
    if (e.text.trimStart().startsWith('/pia:')) return next(e)
    const m = /(?:^|\s)\/pia:([a-z][a-z-]*)\b([^\n]*)/.exec(typedText(e.text))
    if (!m) return next(e)
    const skill = m[1] ?? ''
    const rest = (m[2] ?? '').trim()
    const exists = await $.fs.exists(`${root}/skills/${skill}/SKILL.md`)
    if (!exists) return next(e)
    const note = `The human typed /pia:${skill} inside this message, where Claude Code does not run it. `
      + `Treat it as running that command: after the rest of the message, read ${root}/skills/${skill}/SKILL.md `
      + `and follow it${rest ? `, with the arguments "${rest}"` : ''}.`
    return next({ ...e, context: [...(e.context ?? []), note] })
  })

  // The person closed the round's pane (Escape, its close button): the band's button opens it again.
  on('ui.close', async ($, e, next) => {
    if ((e as { id?: string }).id === PANE) await update($, roundOpen, () => false)
    return next(e)
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const t = (await read($, spanish)) ? WORDS.es : WORDS.en
    const w = (await read($, works)).find(x => x.ledger)
    const l = w?.ledger
    if (!w || !l) return <Text dimColor>{t.empty}</Text>
    const mark = (s: string) => s === 'done' ? ['✓', 'green'] : s === 'doing' ? ['◐', 'yellow'] : s === 'ask' ? ['!', 'red'] : s === 'dropped' ? ['–', 'gray'] : ['○', 'gray']
    return (
      <Box flexDirection="column">
        <Text bold>{`${t.list} ${l.round} · ${l.done}/${l.total}`}</Text>
        {l.items.map(i => {
          const [sign, color] = mark(i.state)
          const ask = l.ask.find(a => a.n === i.n)
          return (
            <Box key={`i${i.n}`} flexDirection="column">
              <Text wrap="truncate-end">
                <Text color={color}>{`${sign} `}</Text>
                <Text dimColor>{`${String(i.n).padStart(3)} `}</Text>
                <Text dimColor={i.state === 'done' || i.state === 'dropped'} strikethrough={i.state === 'dropped'}>{i.title}</Text>
              </Text>
              {i.state === 'doing' && i.by ? <Text dimColor wrap="truncate-end">{`      ${i.by}`}</Text> : null}
              {ask ? <Text color="red" wrap="truncate-end">{`      ${ask.question}`}</Text> : null}
            </Box>
          )
        })}
      </Box>
    )
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const led = await read($, works)
    if (!led.length || e.props.hasSurvey) return next(e)
    const t = (await read($, spanish)) ? WORDS.es : WORDS.en
    const a = await read($, awake)
    const team = await read($, mates)
    const small = await read($, collapsed)
    const listOpen = await read($, roundOpen)
    const now = await $.clock.now()
    const ui = $.ui.resolve(e)
    const { Box, Text, Button } = ui
    const owl = e.surface === 'terminal' && 'Raster' in ui
      ? <ui.Raster key="owl" columns={OWL_COLUMNS} rows={OWL_ROWS} cells={OWL_CELLS} />
      : null

    const toggle = async () => {
      const flipped = !small
      await update($, collapsed, () => flipped)
      await $.store.set('collapsed', flipped)
    }
    const withList = led.find(w => w.ledger)
    const toggleList = async () => {
      if (listOpen) {
        await $.ui.close({ id: PANE }).catch(() => undefined)
        await update($, roundOpen, () => false)
      } else {
        const l = withList?.ledger
        await $.ui.open({ id: PANE, title: l ? `${t.list} ${l.round} · ${l.done}/${l.total}` : t.list })
        await update($, roundOpen, () => true)
      }
    }

    // PIA Awake in a few words, at the end of the first line: only "awake", plus what is wrong.
    const warnings: string[] = []
    if (a) {
      if (a.network === 'none') warnings.push(t.offline)
      if (a.network === 'hotspot') warnings.push(t.hotspot)
      if (!a.onAC && a.battery !== null && a.battery < 30) warnings.push(`${t.battery} ${a.battery}%`)
      if (a.lidClosed) warnings.push(a.installed ? t.lid : t.notInstalled)
    }
    const awakeTail = a ? (
      <Text>
        <Text dimColor>{'   '}</Text>
        <Text color={a.holding ? 'yellow' : 'gray'}>{a.holding ? t.holding : t.canSleep}</Text>
        {warnings.length ? <Text color="red">{` · ${warnings.join(' · ')}`}</Text> : null}
      </Text>
    ) : null

    const pill = (word: string, color: string) => (
      <Text bold color="black" backgroundColor={color}>{` ${word} `}</Text>
    )

    const blocks = led.map(w => {
      const l = w.ledger && w.phase === 'test' && w.ledger.round === w.round ? w.ledger : null
      const phase = t.phases[w.phase] ?? w.phase
      const where = w.round ? `${t.round} ${w.round}` : phase
      let status: RenderChildren = null
      if (w.paused) status = pill(`${t.paused} ${t.since} ${clock(w.paused)}`, 'gray')
      else if (l?.ask.length) status = pill(t.needYou, '#ff8c42')
      else if (l?.installed) status = pill(t.yourTurn, '#ff8c42')

      const head = (
        <Text key="h" wrap="truncate-end">
          <Text bold>{workLabel(w)}</Text>
          <Text dimColor>{` · ${where}${w.round ? ` · ${phase}` : ''} · ${w.mode}  `}</Text>
          {status}
          {awakeTail}
        </Text>
      )

      const lines: RenderChildren[] = [head]
      if (small) return <Box key={w.id} flexDirection="column">{lines}</Box>

      if (w.paused) {
        const running = team.filter(m => m.status === 'running').length
        lines.push(
          <Text key="p1" dimColor wrap="truncate-end">
            {running ? t.stillFinishing(running, team.length) : t.allStopped}
          </Text>,
          <Text key="p2" wrap="truncate-end"><Text bold>/pia:continue</Text><Text dimColor>{t.toResume}</Text></Text>,
        )
      } else if (l) {
        const [filled, empty] = bar(l.done, l.total)
        const progress = (
          <Text>
            <Text color="green">{filled}</Text><Text dimColor>{empty}</Text>
            <Text bold>{` ${l.done}/${l.total}`}</Text>
          </Text>
        )
        const ask = l.ask[0]
        if (ask) {
          lines.push(
            <Text key="a1" wrap="truncate-end">
              <Text bold>{`${t.point} ${ask.n}`}</Text>
              <Text>{` · ${ask.question || ask.title}`}</Text>
              <Text dimColor>{` · ${t.asked} ${clock(ask.since)}`}</Text>
            </Text>,
            <Text key="a2" wrap="truncate-end">{progress}<Text dimColor>{` · ${t.others}${l.done}/${l.total}`}</Text></Text>,
          )
        } else if (l.installed) {
          lines.push(
            <Text key="i1" wrap="truncate-end">
              {progress}
              <Text dimColor>{` · ${t.installed} `}</Text><Text bold>{l.installed.at}</Text>
              <Text dimColor>{` ${t.at} ${l.installed.where}${l.note ? ` · ${l.note}` : ''}`}</Text>
            </Text>,
          )
        } else {
          const parts = [`${t.done}`]
          if (l.doing.length) parts.push(`${l.doing.length} ${t.inProgress}`)
          lines.push(
            <Text key="w1" wrap="truncate-end">
              {progress}
              <Text dimColor>{` ${parts.join(' · ')}`}</Text>
              {l.eta_minutes ? <Text><Text dimColor>{' · '}</Text><Text bold>{`~${fmt(l.eta_minutes)}`}</Text><Text dimColor>{` ${t.toInstall}`}</Text></Text> : null}
              {l.note ? <Text dimColor>{` · ${l.note}`}</Text> : null}
            </Text>,
          )
        }
        const doing = l.doing[0]
        if (doing) {
          const since = minutesSince(doing.since, now)
          lines.push(
            <Text key="n" wrap="truncate-end">
              <Text dimColor>{t.now}</Text>
              <Text>{`${doing.n} · ${doing.title}`}</Text>
              <Text dimColor>{`${doing.by ? ` · ${doing.by}` : ''}${since !== null ? ` · ${t.ago(since)}` : ''}`}</Text>
            </Text>,
          )
        } else if (w.doing && !l.installed) {
          lines.push(<Text key="n" dimColor wrap="truncate-end">{`${t.now}${w.doing}`}</Text>)
        }
      } else {
        if (w.steps && w.steps.total && (w.phase === 'implement' || w.phase === 'work')) {
          const [filled, empty] = bar(w.steps.done, w.steps.total)
          lines.push(
            <Text key="s" wrap="truncate-end">
              <Text color="green">{filled}</Text><Text dimColor>{empty}</Text>
              <Text bold>{` ${w.steps.done}/${w.steps.total}`}</Text><Text dimColor>{` ${t.steps}`}</Text>
            </Text>,
          )
        }
        if (w.doing) lines.push(<Text key="d" dimColor wrap="truncate-end">{`${t.now}${w.doing}`}</Text>)
      }
      // An agent reported its task or environment broken (problem.py): said in words, newest first.
      const problem = w.problems?.[0]
      if (problem && !w.paused) {
        const more = (w.problems?.length ?? 1) - 1
        lines.push(
          <Text key="pr" wrap="truncate-end">
            {pill(t.problem, 'yellow')}
            <Text>{` ${problem.what}`}</Text>
            <Text dimColor>{`${problem.count > 1 ? ` ×${problem.count}` : ''}${more ? ` · ${t.moreProblems(more)}` : ''}`}</Text>
          </Text>,
        )
      }
      return <Box key={w.id} flexDirection="column">{lines}</Box>
    })

    // A teammate with nothing in its log for a long while shows up here, so the human sees it without asking.
    const silent = team
      .filter(m => /^(implementer|helper)-/.test(m.name))
      .map(m => {
        const log = led.flatMap(w => w.agents).find(x => x.name === m.name)
        const q = log ? minutesSince(log.updated, now) : null
        return q !== null && q >= STALL_MINUTES ? `${m.name} ${t.stalls(q)}` : ''
      })
      .filter(Boolean)
    const silentLine = !small && silent.length && !led.some(w => w.paused)
      ? <Text key="silent" color="yellow" wrap="truncate-end">{silent.join(' · ')}</Text>
      : null

    const buttons = (
      <Box key="buttons" flexDirection="column" flexShrink={0}>
        <Button key="toggle" label={small ? t.show : t.hide} plain dimColor onPress={toggle} />
        {withList && !small ? <Button key="list" label={t.list} plain dimColor={!listOpen} onPress={toggleList} /> : null}
      </Box>
    )

    return (
      <Box flexDirection="row" gap={2}>
        {owl && !small ? (
          // A fixed box, top-aligned: in a taller band the row would otherwise stretch the owl apart.
          <Box key="owl-box" width={OWL_COLUMNS} height={OWL_ROWS} flexShrink={0} flexGrow={0} alignSelf="flex-start" marginRight={1}>
            {owl}
          </Box>
        ) : null}
        <Box flexDirection="column" flexGrow={1} flexShrink={1} minWidth={0}>
          {blocks}
          {silentLine}
        </Box>
        {buttons}
      </Box>
    )
  })
}

