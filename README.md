<p align="center"><img src="assets/pia-owl.svg" width="128" alt="PIA, a pixel-art owl"></p>

# PIA

**Decision Driven Development (DDD).** A good agentic system, given an intention, resources and context, should work for hours, even all night. Your attention goes only to the decisions.

PIA is a workflow for coding agents, packaged as a Claude Code plugin. You say what you want. PIA talks it through with you while a scout investigates in parallel, turns the whole thing into decisions, and builds it. It writes long, exhaustive documents and every decision for itself: the **decision map** is the agents' memory, and it grows with every work. You decide what matters in the talk, test in rounds, and open the map when you want to dig in.

PIA only does what a session can't do by itself — memory across works, continuity after a compaction, autonomy while you're away, and that map. How to investigate, how to plan the steps and how to write the code is left to the model.

→ Why: [PHILOSOPHY.md](PHILOSOPHY.md)

## How it works

```
you: /pia:new <what you want>
  │
  ├─ Talk        one conversation that is the intention AND the research.
  │              The scout investigates while you talk, so the questions come informed.   🤖 research.md
  ├─ Decisions   every choice becomes a decision, already decided                         🤖👤 decisions.md
  │              ── mode "in-the-loop": stop here and wait for you (default: keep going)
  ├─ Implement   the implementer works out its own steps and builds it                   🤖 logs/
  └─ Test        rounds: you test, give feedback, a fresh implementer fixes it — for as long as you want.
                 Only you close the work.
```


- **Agents always decide.** Each decision comes with the recommended answer already chosen and the reason. You approve or change it. What you settle during the talk is recorded as decided by you.
- **Decisions have permanent IDs** (`D-017`) across the whole project. Change one later and PIA shows what depends on it.
- **Decisions have weight** (🔴 high, 🟡 medium, 🟢 low) and an area, so you read what matters first.
- **Decisions are memory.** New work reads past decisions to recommend the way you'd choose.
- **Nothing stops the work:** automatic compaction for the lead and every teammate, logs to resume from, replaceable agents, and a way for any agent to report a broken task or environment (`scripts/problem.py`) that reaches you as a notification and a line in the band.
- **The Mac keeps working with the lid closed** while agents work (PIA Awake), and sleeps again the moment nothing runs — with battery and heat guards, and your iPhone's hotspot if the Wi-Fi drops.
- **The owl tells you when you're needed, in every mode:** a native notification with its own sound when a round is on your devices, something only you can decide comes up, everything is paused, an agent is really stuck, or Claude needs your permission.
- **You see it without asking:** above the prompt, the owl and three lines — the work, round and mode; how far the round is (items done, the time left, *te toca*, *te necesito*, *en pausa*); and what is being done right now. A button opens the round's list beside the chat.
- **A real pause:** `/pia:pause` (or saying *pausa*) lets every agent finish its step and stop; the Mac stays awake until the last one has. `/pia:continue` picks it up.

## A decision

```markdown
### D-017 · Where is the PDF generated?  🔴 High

**Context:** Reports can be exported as PDF. The PDF can be drawn on the phone or on the server.

- **A) On the phone:** works offline, but each device renders it slightly differently
- **B) On the server:** identical everywhere, but needs a connection

**✅ Decided: B.** The report must look the same for every client. Consistent with D-004 (online-only).
**Area:** reports · **Depends on:** D-004 · **Affects:** how the export endpoint is built
**Status:** agent
```

## Install

Requires Claude Code **2.1.278+** (agent teams, teammate auto-compaction, and `AGENTS.md` as project instructions) and `python3`. Keep-awake uses macOS `caffeinate`, and is skipped where it isn't available.

```
/plugin marketplace add BernardoOlisan/Pia
/plugin install pia@pia
```

For local development, from a clone: `claude --plugin-dir /path/to/Pia`.

**PIA Awake** (macOS, optional): once, in a Terminal window, so the Mac keeps working with the lid closed while a work runs —

```
bash <the plugin's folder>/scripts/awake-install.sh
```

`/pia:init` prints the exact command for your install.

It asks for your password once, to install a sudoers rule for exactly four commands (`pmset -a disablesleep 1|0`, `pmset -a lowpowermode 1|0`), a LaunchAgent that puts sleep back within a minute if anything ever crashes, and, if you want, your iPhone's hotspot. `--uninstall` removes all of it. Without it PIA still runs `caffeinate`, which keeps an open Mac awake but not a closed one.

The first notification asks macOS for permission; allow it. PIA's notifications speak the language in `~/.pia/config.json` (`"language": "es"`).

## Commands

| Command | What it does |
|---|---|
| `/pia:init` | Set up PIA in a repo: `.pia/`, import `docs/RULES.md` as 📌 Binding decisions, move `CLAUDE.md` to `AGENTS.md` and point it at PIA, enable auto-compaction (400k tokens) and agent teams. Restart Claude Code afterwards. |
| `/pia:new <what you want>` | Start a work. Keeps the machine awake, talks it through with you while a scout investigates, then keeps going without stopping at the map (the default, `out-of-the-loop`). `--in-the-loop` stops at the map; `--away` skips the talk and lets the agents decide everything. |
| `/pia:transcribe` or **⌥Space** | Just dictation, no PIA: the island records until you click it (or press ⌥Space again), `gpt-transcribe` writes it, and the text is copied to your clipboard. Never reaches Claude. |
| `/pia:transcribe follow` or **⌥⇧Space** | The same, but this take is **added** to the last one. The clipboard carries everything said since the last fresh take, one blank line between takes. |
| `/pia:disposable <what you want>` | A **disposable** work: PIA's log, `## Now`, talk and resume-from-anywhere, with no team and **nothing in the repo** (it lives in `~/.pia/disposable/`). For small projects and quick jobs. `drop` deletes it; `adopt` turns it into a normal work. |
| `/pia:diagram [what]` | Only when you ask: a flow, a sequence, a database schema or a map of the code, always in the same dark look. Agents write the text and PIA draws it; the lead may offer one, and just saying "draw me a diagram" works too. |
| `/pia:status` | Where every work stands, disposable ones too. |
| `/pia:pause [work]` | Every agent finishes the step it is on and stops; the Mac sleeps only once the last one has. |
| `/pia:continue [work]` | Resume a work: after a pause, after reviewing its decisions, or in a new session. |
| `/pia:change D-017 <answer>` | Change a decision and see its impact. |
| `/pia:in-the-loop [work]` | Stop at the decision map and wait for you to review it. |
| `/pia:out-of-the-loop [work]` | Don't stop at the map (default). Said mid-talk it means "ya, dale": the questions you haven't answered become decisions. `--default` on either changes the project default. |
| `/pia:compact <tokens>` | Change the auto-compaction window, e.g. `400k`. Implementers and their helpers hand off earlier, at 300k by default (`cap` in `.pia/config.json`). |

### The island

While you dictate, the island in the notch draws what Voice Memos draws: the live waveform on one side, the elapsed time on the other, both in red. On a screen with no notch — an external monitor — it floats as a full pill instead, and it follows you across screens and across Desktops.

- **One click** stops the take. So does ⌥Space.
- **Two clicks** show this month's cost beside the waveform, as a quiet white hint; two more hide it again. It is hidden by default.
- **A `+` beside the clock** means this take is being added to what you already said (⌥⇧Space).
- **Cyan instead of red** means there is no network: the take is transcribed on the Mac with Parakeet, offline.

Every take is kept, audio and text, in `~/Library/Application Support/PIA Voice/takes/` (about 40 MB a week); delete the folder whenever you want the space back. The words the transcriber should know — your projects, people, tools — go in `vocabulary.txt` in that same folder. Details in [voice/README.md](voice/README.md).

### Composing one prompt out of several takes

Stop to think, then carry on: ⌥⇧Space records a take that is **added** to the last one instead of replacing it, so when you paste you get the whole thought, one blank line between takes. ⌥Space starts over. The accumulated text lives in `~/Library/Application Support/PIA Voice/buffer.txt`, so it survives a restart.

### Dictation cost

Dictation costs $0.0045 per minute (`gpt-transcribe`). The total starts again at `$0.000` every month. To reset it sooner, stop the dictation process and delete its ledger:

```
pkill -f "pia-voice dictate serve"; rm -f ~/Library/Application\ Support/PIA\ Voice/dictation.json
```

The process keeps the total in memory, so deleting the file alone isn't enough. It starts again with Claude Code, or right away (already recording) with `/pia:transcribe`. As an alias, in `~/.zshrc`:

```
alias pia-transcribe-reset='pkill -f "pia-voice dictate serve"; rm -f ~/Library/Application\ Support/PIA\ Voice/dictation.json && echo "PIA Transcribe: cost reset to \$0.000"'
```

## In your project

```
.pia/
├── PIA.md            how agents work here (source of truth, readable by any agent)
├── DECISIONS.md      📌 Binding decisions + one line per decision ever made
├── config.json       default mode, compaction window
└── work/003-export-pdf/
    ├── state.json    phase, round, mode
    ├── talk.md       👤 the conversation, round by round, open until you close the work
    ├── research.md   🤖
    ├── decisions.md  👤 what is decided now, by weight
    ├── decisions-history.md  🤖 what changed cards used to say
    ├── log.md        🤖 the lead's summary
    ├── round.json    🤖 the current round's items and their state (the band reads it)
    ├── diagrams/     🤖 the source of each diagram you asked for
    └── logs/         🤖 one log per agent: implementer-003, implementer-003-2-1 (round 2), …
```

Disposable works live outside the repo, in `~/.pia/disposable/`.

👤 for you · 🤖 for agents

## Notes

- **Unattended runs:** teammate permission prompts appear in the lead's session and would wait for you. For overnight work, run Claude Code in a permission mode that won't block, e.g. `claude --permission-mode auto`.
- **Other sessions** in a PIA project compact normally at the same window, with nothing from PIA injected.
- **Several works at once:** fine up to implementation; only one work implements at a time.
- **Lead sessions are named** `PIA lead 003` (or `PIA disposable 001`): `claude --resume "PIA lead 003"` and the lead knows what to do.
- **Decision IDs and work numbers never collide across branches:** each branch continues its own order and skips numbers used in other branches or worktrees.
- **Keys never reach Claude:** a prompt with an API key in it is refused before it is sent (put it in 1Password and use `op://`). Claude Code may still keep the typed text in its local history, so rotate a key you pasted.
- **Logs keep real time:** agents log through `scripts/log.sh`, which stamps the machine's clock and refreshes `## Now` on every entry.
- **Interrupting or restarting Claude Code** stops in-process teammates. PIA picks up from the logs; Claude Code asks you before a stopped agent is replaced.
- **Agent teams are experimental** in Claude Code. If they're off, PIA runs the same roles as named subagents.
- Status: early. Built in the open; expect changes.
