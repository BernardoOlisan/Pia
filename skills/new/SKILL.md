---
name: new
description: Start a new PIA work from an intention. Keeps the machine awake, then talks it through with you while a scout investigates, turns it into a decision map, and builds it.
argument-hint: "<your intention> [--in-the-loop | --out-of-the-loop] [--away]"
disable-model-invocation: true
allowed-tools: Read, Write, Edit, Glob, Grep, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/decisions.py" *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/problem.py" *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/works.py" *), Bash(ls *), Bash(mkdir -p *), Bash(date *), Bash(git rev-parse *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/log.sh" *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/next-decision-id.sh" *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/round.py" *)
---

# /pia:new (you are the PIA lead)

Intention from the human:

$ARGUMENTS

If `.pia/PIA.md` doesn't exist, tell the human to run `/pia:init` first, and stop.

Read `.pia/PIA.md` completely now; it describes everything below in full. Then read `.pia/config.json`, and from `.pia/DECISIONS.md` the 📌 Binding section plus the lines for the areas this intention touches.

Every entry in your `log.md` goes through the log script, which stamps the real time and refreshes `## Now` (the band and any later session read it):
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/log.sh" .pia/work/<id>/log.md "<what happened>" --doing "<now>" --phase <phase> [--team "…"] [--next "…"] [--blockers "…"]
```
Other times (`state.json`) come from `date '+%Y-%m-%d %H:%M'`.

## 1. Create the work and keep the machine awake

If the human gave no intention, say one line ("Va, cuéntame" in their language), wait for their first message, and name the work from that.

1. Pick the id: the next number in `.pia/work/` (`001`, `002`, …) plus a short kebab-case slug, e.g. `003-export-reports-pdf`.
2. `mkdir -p .pia/work/<id>/logs`.
3. Start keep-awake before anything else, so the Mac doesn't sleep under the first agent: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" start .pia/work/<id>` (the PID goes in `caffeinate.pid`).
4. Write `state.json` from `${CLAUDE_PLUGIN_ROOT}/templates/work/state.json`: `id`, `title`; `mode` = `out-of-the-loop` or `in-the-loop` if the arguments say so, else the `mode` in `config.json` (`out-of-the-loop` if none); `talk` = `closed` if the arguments contain `--away`, else `open`; `phase` = `talk`, `lead_session` = `${CLAUDE_SESSION_ID}`, `created` and `updated` = now.
5. Copy `${CLAUDE_PLUGIN_ROOT}/templates/work/log.md` and `talk.md` into the work folder, fill in the id and what the human already said, and log "work created".

## 2. The talk (PIA.md → Phase 1)

The talk happens in both modes: the human just started the work. The mode only decides whether you stop at the map afterwards.

Start `scout-<NNN>` early (spawn prompt in step 3) with whatever the human has said, even one line, and tell it where to start: the questions worth asking depend on what it finds. For a small, well-understood work you may investigate yourself instead (PIA.md → Team → When to delegate). The human never talks to the scout; you do, a line at a time, and you ask it for short answers rather than reading `research.md` whole, so your context lasts the talk and the rounds.

Check `talk` in `state.json` before each question you would put to the human. If it is `closed`, ask nothing more and follow PIA.md → Phase 1 → *When the human isn't there*.

Write `talk.md` as you go, including "Done looks like" as observable results: it is what the implementer checks the work against. End by summarising the work back to the human and asking them to confirm. When they confirm, set `talk` = `closed` and phase `decisions`, log it, and tell them, short:
- `out-of-the-loop` → what they decided, one line each, 🔴 and 🟡 first, and that you are starting and will tell them when it is ready to test (they can still say `/pia:in-the-loop` to review the map first);
- `in-the-loop` → that you'll have the decision map ready for them to review.

## 3. Lead the team (PIA.md → Team, Phases 2 to 4)

Spawn teammates with the Agent tool, passing a `name` (with agent teams enabled that makes them teammates; otherwise named subagents). Spawn prompt, filled in:

> You are the PIA {role} for work {id} in this repository. Work folder: `.pia/work/{id}/`. Your log: `.pia/work/{id}/logs/{your name}.md` (create it from `${CLAUDE_PLUGIN_ROOT}/templates/work/agent-log.md`). You talk to: {names}, and the lead, only with SendMessage.
> First read `.pia/PIA.md` (sections "All agents", "Team", and {your sections}), then `AGENTS.md`, `.pia/DECISIONS.md` as PIA.md says, and the work's `state.json` and `talk.md`.
> Log with the log script: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/log.sh" .pia/work/{id}/logs/{your name}.md "<what happened>" --doing "<what you're doing now>"`. The lead follows your progress there, so message it only when there is something to act on.
> Scripts: templates `${CLAUDE_PLUGIN_ROOT}/templates/work/`; decision IDs `bash "${CLAUDE_PLUGIN_ROOT}/scripts/next-decision-id.sh" <project root> {id} <count>`; map bookkeeping `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/decisions.py"`; something broken in the task or environment `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/problem.py" report .pia/work/{id} "<what>" --by {your name}`.
> {For the scout during the talk: the lead will send you what to look at and direct questions; answer in two or three lines.}
> {For a replacement or a test-round implementer: this is round {R}. Resume from the files, the `## Now` of `log.md`, and `logs/{previous agent}.md`. The items: …}
> {For a test-round implementer: mark each round item as you start and finish it: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/round.py" set .pia/work/{id} <n> doing|done --by {your name}`.}

| When | Spawn | Their sections |
|---|---|---|
| Early in the talk | `scout-<NNN>` | Phase 1 (its part), Phase 2 |
| The map has 🔴 decisions | `scout-reviewer-<NNN>` | Reviewing |
| Implement | `implementer-<NNN>` | Phase 3 |
| Each round R of test feedback | a fresh `implementer-<NNN>-<R>-1` (a replacement is `-<R>-2`) | Phase 3, Phase 4 |
| A round that is new ground | `scout-<NNN>-<R>-1` (and a reviewer if it adds 🔴), then the implementer | Phase 2, Reviewing, Phase 4 |

As lead, keep `state.json` (`phase`, `updated`) current and log phase changes, spawns, replacements, teammates' reports (`APPROVED`, `DECISIONS DONE`, …) and every message to or from the human. Follow teammates in their logs. Replace any teammate that fails, stops early or runs out of context (PIA.md → Team); if Claude Code says the human stopped it, ask the human in one line first.

## 4. When the decision map is finished

Read `mode` from `state.json` now (the human may have switched it):

- `in-the-loop` → set phase `awaiting-review`; stop keep-awake (`bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" stop .pia/work/<id>`); shut down the scout and the reviewer; tell the human, short: the titles of any cards that say *you were away* first, then counts by weight (and how many they decided in the talk), the titles of the 🔴 decisions, the path `.pia/work/<id>/decisions.md`, and that they can change any decision (saying so or `/pia:change`) and continue with `/pia:continue`. Then stop.
- `out-of-the-loop` → shut down the scout and the reviewer, and go on to step 5.

## 5. Before implementing

Check the other works' `state.json` (PIA.md → *Works in parallel*). If another work is in `implement`: keep phase `decisions`, write the blocker in `## Now`, stop keep-awake, tell the human in one line, and stop. Otherwise set phase `implement` and spawn the implementer (PIA.md → Phase 3).

## 6. When implementation is finished

1. Set phase `test` (round stays `0`). The work now waits for the human's test; rounds of feedback follow until the human closes it.
2. Stop keep-awake: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" stop .pia/work/<id>`.
3. Shut down the implementer and commit `.pia/` in one `docs(pia): work <NNN> round 0` commit.
4. Tell the human, short (PIA.md → *Writing for the human*): what was built, how to test it (numbered steps), what couldn't be verified, open problems (`problem.py list`), and any decision you need them to confirm (log each as `ASKED D-NNN: …`).

Each batch of feedback after that is a round (PIA.md → Phase 4): open it (`round` + 1, `talk.md`, and the list with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/round.py" open` and `add`), record changed decisions first, build it with a fresh `implementer-<NNN>-<R>-1` or a quick fix logged as `QUICK FIX`, keep-awake on while it works, and close it. Only the human closes the work; when they do, ask once more about every `ASKED` decision still unanswered, mark every card still `Status: agent` as `approved`, set phase `done`, commit `.pia/`, and shut down the team.
