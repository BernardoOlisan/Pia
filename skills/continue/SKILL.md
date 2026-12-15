---
name: continue
description: Resume a PIA work after reviewing its decision map, after a restart, or in a new session. Picks up from state.json and the logs.
argument-hint: "[work id or number]"
disable-model-invocation: true
allowed-tools: Read, Write, Edit, Glob, Grep, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/decisions.py" *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/works.py" *), Bash(ls *), Bash(mkdir -p *), Bash(date *), Bash(git rev-parse *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/log.sh" *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/next-decision-id.sh" *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/round.py" *)
---

# /pia:continue (resume as the PIA lead)

**Work:** $ARGUMENTS

1. **Find the work.** `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/works.py" list` lists every work of this project, in the repo (`.pia/work/`) and disposable ones (outside it). Match the argument against their ids (a number like `3` or `003` is enough; if a repo work and a disposable one share the number, ask). With no argument: if exactly one work is not `done`, use it; otherwise list the active ones (id, kind, title, phase, round) and ask which.
   **A disposable work** (`"kind": "disposable"`) is led by `/pia:disposable`'s rules: read `${CLAUDE_PLUGIN_ROOT}/skills/disposable/SKILL.md` and continue from its *While you work*, with the folder `works.py` gave; steps 2–3 below apply with that folder instead of `.pia/work/<id>`, and the plugin's `templates/project/PIA.md` instead of `.pia/PIA.md`.
2. **A work from older PIA** has no `round` in `state.json`. If it is in `test`, count the rounds of feedback it has already had — the `### … Test feedback, round N` / `### … Round N` headings in `talk.md`, or the implementers that fixed feedback in `logs/` — and write that number as `round`, so the next round is the right one (002 after six rounds opens round 7, with `implementer-002-7-1`). Old agent names stay as they are.
3. **Load it.** Read `.pia/PIA.md` completely, then the work's `state.json`, `talk.md`, the `## Now` of `log.md`, and the `## Now` of each file in `logs/`. Set `lead_session` = `${CLAUDE_SESSION_ID}` and update `updated` (time from `date '+%Y-%m-%d %H:%M'`). Log that the lead resumed, with the log script: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/log.sh" .pia/work/<id>/log.md "lead resumed" --doing "<now>" --phase <phase>`. Every later entry goes through the script too.
4. **A paused work** (`paused` in `state.json`): remove `paused`, start keep-awake if the phase has agents working, log `RESUMED`, and send `RESUME` to the teammates still alive; spawn the next attempt for any that are gone (they resume from their logs). Then carry on below.
5. **Continue from the phase.** You are the lead: follow `/pia:new` steps 2 to 6 (spawn prompt, team table, mode check, parallel check) and PIA.md from here.

| Phase | What to do |
|---|---|
| `talk` | Check `talk` in `state.json` first. `open` (or missing) → carry on the conversation from where it stopped. `closed` → don't ask anything: close the talk yourself (PIA.md → Phase 1 → *When the human isn't there*) and go to `decisions`. Either way, start caffeinate if it isn't running, and spawn a fresh `scout-<NNN>` if the old one is gone — it resumes from `research.md` and its own log. |
| `decisions` | If `## Now` says it is waiting for another work to finish implementing, check again (PIA.md → *Works in parallel*): still blocked → tell the human and stop; free → **start caffeinate** and move to implement. Otherwise it was interrupted: **start caffeinate** and spawn a fresh scout (and its reviewer, if the map has 🔴 decisions and wasn't approved yet), telling them to resume from the files, `## Now` in `log.md`, and the log of the agent they replace. |
| `implement` | Work was interrupted. **Start keep-awake** (`bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" start .pia/work/<id>`; it does nothing if already running). Spawn a replacement implementer (next attempt number, PIA.md → Team); it resumes from the `## Steps` checklist in the previous implementer's log. |
| `awaiting-review` | The human has reviewed the map. Mark every card still `Status: agent` as `approved` (in `decisions.md` and `DECISIONS.md`). **Start caffeinate**, check *Works in parallel*, set phase `implement` and spawn the implementer. |
| `test` | Read `round` in `state.json` (missing = `0`) and the last round in `talk.md`. If the log shows a round still being built (no `FIXES DONE` after its `ROUND <R> opened`), it was interrupted: start keep-awake and spawn the next attempt for that round. Otherwise the work waits for the human: ask for their test feedback (or use what they just wrote) and open the next round (PIA.md → Phase 4), with its list (`round.py open` and `add`). A work from before the round's list has no `round.json`: start it with this round. Never set `done` unless the human says the work is done. |
| `done` | Tell the human it's done; ask if they want to reopen it (phase `test`, a new round). |

Keep-awake rule, always: on while agents (or you, in a quick fix) work; off when the work waits for the human (`awaiting-review`, `test` between rounds, blocked) or is `done`.
