import type { Shaped } from 'claude-code'

/** A work this session leads, as the band draws it. */
export type BandWork = {
  id: string
  dir: string
  kind: 'repo' | 'disposable'
  title: string
  phase: string
  round: number
  mode: string
  doing: string
  agents: { name: string; doing: string; updated: string }[]
  /** When the work was paused (`state.json` → `paused`), else empty. */
  paused: string
  /** The current test round's list (round.py), or null before a round has one. */
  ledger: Ledger | null
  /** The implementer's `## Steps` while the work is built: checked and total. */
  steps: { done: number; total: number } | null
  /** Open problems agents reported with problem.py, newest first. */
  problems?: { n: number; what: string; count: number; since: string }[]
}

/** One item of a round's list. */
export type LedgerItem = { n: number; title: string; state: string; by: string }

/** The round's list as round.py summarises it. */
export type Ledger = {
  round: number
  total: number
  done: number
  doing: { n: number; title: string; by: string; since: string }[]
  ask: { n: number; title: string; question: string; since: string }[]
  items: LedgerItem[]
  installed: { at: string; where: string } | null
  note: string
  eta_minutes: number | null
}

/** What PIA Awake last wrote, trimmed to what the band shows. */
export type AwakeView = {
  holding: boolean
  installed: boolean
  lidClosed: boolean
  battery: number | null
  onAC: boolean
  network: string
}

/** A teammate of this session, by its name in the team. */
export type Mate = { name: string; status: string }

declare module 'claude-code' {
  interface PluginState {
    pia: {
      works: Shaped<BandWork[]>
      awake: AwakeView | null
      mates: Mate[]
      collapsed: boolean
      spanish: boolean
      roundOpen: boolean
    }
  }
}
