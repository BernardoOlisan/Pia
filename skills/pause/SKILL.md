---
name: pause
description: Pause a PIA work for real - every agent finishes the step it is on and stops, the Mac stays awake until the last one has stopped, and /pia:continue picks it up again.
argument-hint: "[work id or number]"
disable-model-invocation: true
allowed-tools: Read, Edit, Glob, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/works.py" *), Bash(ls *), Bash(date *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" *), Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/log.sh" *)
---

# /pia:pause

**Arguments:** $ARGUMENTS

Find the work among `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/works.py" list`: the id or number given; else the work this session leads (`lead_session` = `${CLAUDE_SESSION_ID}`) that isn't `done`; else the only work that isn't `done`; else list the active ones and ask.

Then follow `.pia/PIA.md` → *Pause* (a disposable work: the plugin's `templates/project/PIA.md`):

1. Set `"paused": "<date '+%Y-%m-%d %H:%M'>"` and `updated` in its `state.json`. Log `PAUSE requested` with the log script (`--doing "pausing"`).
2. Send `PAUSE` to every teammate still alive: *finish the step you are on, leave the code building and the files consistent, log `PAUSED: <where you stopped>`, answer `PAUSED`, then do nothing until RESUME.* If you are doing a quick fix yourself, finish the edit you are on and stop.
3. **Leave keep-awake on** until every teammate has answered `PAUSED` or is idle. Tell the human in one line: who is still finishing, and that you'll tell them when all have stopped.
4. When all have stopped: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/awake.sh" stop <work folder>`, then log `PAUSED: everyone stopped at <one line of where things are>` (this notifies the human). Reply in one line: where it stopped, and that `/pia:continue` resumes it.

If the work is waiting for the human anyway (`awaiting-review`, or `test` with no round being built), there is nothing to stop: set `paused` all the same, so nothing starts, and say so in one line.
