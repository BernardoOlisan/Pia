#!/usr/bin/env python3
"""PostToolUse hook: stop an implementer or a helper whose context has grown past PIA's cap.

Auto-compaction (`autoCompactWindow`) is one number for a whole session: the lead, its scouts and every
agent they spawn. The lead and the scouts keep it (400k by default). Implementers and the helpers they
spawn re-read their whole context on every turn and spend most of a work's tokens, so they get a smaller
cap (300k by default): past it, this hook tells the agent to finish its step, leave its log ready, and
hand off. The lead (or the implementer, for a helper) starts a fresh one that resumes from the log.

Which agent is it? Inside a subagent the hook input carries `agent_id`; its `.meta.json` beside the
subagent's transcript gives `agentType` (the name, for a teammate) and `parentAgentId`.
  - implementer: agentType `implementer-…`
  - helper:      agentType `helper-…`, or any agent an implementer spawned (parentAgentId `aimplementer-…`)
Everything else (the lead, scouts, scout reviewers, their helpers, any non-PIA session) is left alone.

Caps come from `.pia/config.json` → `"cap": {"implementer": 300000, "helper": 300000}`.
Why 300k and not 200k: at 200k, works 018–023 replaced 23 agents; each replacement re-reads the work's
files from the start. Raised on 2026-12-15 so an agent hands off less often; compare with
scripts/measure.py (cost per work, replaced agents) and move it back if the cost per work went up.
The agent is told once at the cap and once more at 1.25× the cap; never more.
Any failure exits 0 silently: a broken hook must never stop the work.
"""
import json
import os
import re
import sys
from pathlib import Path

DEFAULT_CAPS = {"implementer": 300_000, "helper": 300_000}
TAIL_BYTES = 512 * 1024

MESSAGES = {
    "implementer": (
        "PIA context cap: your context is at {k}k tokens, past the {cap}k cap for implementers "
        "(PIA.md → Team → Context cap). Finish the step you are on (leave the code building and the files "
        "consistent), bring `## Steps` and `## Now` in your log up to date with exactly what is done and what "
        "is left, log `CONTEXT FULL: <where you stopped>`, send the lead `CONTEXT FULL`, and stop. Don't start "
        "another step. The lead replaces you with the next attempt, which resumes from your log."
    ),
    "helper": (
        "PIA context cap: your context is at {k}k tokens, past the {cap}k cap for helpers "
        "(PIA.md → Team → Context cap). Finish what you are on, don't start anything new, and end now with "
        "your report: what is done, what is left, and the words `CONTEXT FULL`. Whoever spawned you starts a "
        "fresh helper for what is left."
    ),
}


def pia_root(cwd):
    """The nearest folder (cwd or above) with .pia/config.json, or None outside a PIA project."""
    p = Path(cwd or ".").resolve()
    for d in (p, *p.parents):
        if (d / ".pia" / "config.json").is_file():
            return d
    return None


def caps_for(root):
    caps = dict(DEFAULT_CAPS)
    try:
        cfg = json.loads((root / ".pia" / "config.json").read_text() or "{}")
        for role, value in (cfg.get("cap") or {}).items():
            if role in caps and int(value) >= 50_000:
                caps[role] = int(value)
    except Exception:
        pass
    return caps


def agent_files(data):
    """(transcript, meta) for the subagent this hook fired in, or (None, None)."""
    agent_id = data.get("agent_id")
    if not agent_id:
        return None, None
    tp = Path(data.get("agent_transcript_path") or data.get("transcript_path") or "")
    if tp.name.startswith("agent-"):
        transcript = tp
    else:
        # The main session's transcript: <project>/<session>.jsonl → <project>/<session>/subagents/
        transcript = tp.with_suffix("") / "subagents" / f"agent-{agent_id}.jsonl"
    return transcript, transcript.with_name(transcript.name[: -len(".jsonl")] + ".meta.json")


def role_of(meta, data):
    kind = str(meta.get("agentType") or data.get("agent_type") or "")
    parent = str(meta.get("parentAgentId") or "")
    if re.match(r"implementer-", kind):
        return "implementer"
    if re.match(r"helper-", kind) or parent.startswith("aimplementer-"):
        return "helper"
    return None


def context_tokens(transcript):
    """Context of the agent's latest request: input + cache write + cache read."""
    size = transcript.stat().st_size
    with open(transcript, "rb") as fh:
        fh.seek(max(0, size - TAIL_BYTES))
        lines = fh.read().decode("utf-8", "replace").splitlines()
    for line in reversed(lines):
        if '"usage"' not in line:
            continue
        try:
            usage = json.loads(line)["message"]["usage"]
        except Exception:
            continue
        return sum(int(usage.get(k) or 0) for k in
                   ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return 0


def state_file(session, agent_id):
    base = Path(os.environ.get("PIA_STATE_DIR") or
                Path.home() / "Library" / "Application Support" / "PIA" / "context-cap")
    return base / f"{session}-{agent_id}"


def main():
    data = json.loads(sys.stdin.read() or "{}")
    root = pia_root(data.get("cwd"))
    if root is None:
        return
    transcript, meta_path = agent_files(data)
    if transcript is None or not transcript.is_file():
        return
    try:
        meta = json.loads(meta_path.read_text())
    except Exception:
        meta = {}
    role = role_of(meta, data)
    if role is None:
        return
    cap = caps_for(root)[role]
    tokens = context_tokens(transcript)
    if tokens < cap:
        return

    # Told once at the cap, once more at 1.25× the cap.
    level = 2 if tokens >= cap * 1.25 else 1
    marker = state_file(data.get("session_id", "?"), data["agent_id"])
    try:
        told = int(marker.read_text().strip() or 0)
    except Exception:
        told = 0
    if told >= level:
        return
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(str(level))

    text = MESSAGES[role].format(k=round(tokens / 1000), cap=round(cap / 1000))
    if level == 2:
        text = "Second notice. " + text
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
