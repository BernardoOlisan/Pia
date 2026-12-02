---
name: status
description: Show where every PIA work in this project stands: phase, mode, decisions by weight, keep-awake, and what's happening now.
argument-hint: "[work id or number]"
allowed-tools: Read, Glob, Grep, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/decisions.py" *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/works.py" *), Bash(ls *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/round.py" *)
---

# /pia:status

**Work (optional):** $ARGUMENTS

For each work `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/works.py" list` prints (repo and disposable; or just the one given), read the summary line of `decisions.md` (if any) and the `## Now` section of `log.md`, and run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" status <its folder>`. Mark disposable works with *(disposable)* after the id, and works from another worktree with their branch (`branch` in the listing). For a work in `test` with a round's list, put its progress in *Now* (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/round.py" show <folder>`: done/total, ready to test, items waiting on the human).

Reply with one short table, newest first, in the human's language:

| Work | Phase | Round | Mode | Decisions | Awake | Now |
|---|---|---|---|---|---|---|

Then, only if something needs the human, one line each: works in `awaiting-review` (read their `decisions.md`), works in `test` (waiting for test feedback), works waiting for another work to finish implementing, paused works, caffeinate running on a work that is waiting or done (offer to stop it), and **works left behind**: not `done`, with nothing logged for 7 days or more (the newest `Updated` in `log.md` and `logs/`) — say how long, and offer to close them (only the human closes a work).
