#!/usr/bin/env python3
"""Tests for scripts/context-cap.py. Run: python3 tests/context-cap.test.py

Builds a fake PIA project and a fake Claude Code session folder (main transcript + subagents/ with
agent-<id>.jsonl and .meta.json, the layout Claude Code writes), then feeds the hook the input it gets
inside a subagent: `agent_id`, `agent_type`, and the MAIN session's `transcript_path` (checked live).
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOOK = HERE.parent / "scripts" / "context-cap.py"


class World:
    def __init__(self, config=None):
        self.tmp = Path(tempfile.mkdtemp())
        self.project = self.tmp / "repo"
        (self.project / ".pia").mkdir(parents=True)
        (self.project / ".pia" / "config.json").write_text(json.dumps(config or {"compact": 400000}))
        self.sessions = self.tmp / "claude-projects" / "repo"
        self.session = "S1"
        self.subagents = self.sessions / self.session / "subagents"
        self.subagents.mkdir(parents=True)
        (self.sessions / f"{self.session}.jsonl").write_text("")
        self.state = self.tmp / "state"

    def agent(self, agent_id, agent_type, context, parent=None):
        meta = {"agentType": agent_type, "spawnDepth": 1}
        if parent:
            meta["parentAgentId"] = parent
        (self.subagents / f"agent-{agent_id}.meta.json").write_text(json.dumps(meta))
        usage = {"input_tokens": 2, "cache_creation_input_tokens": 1000,
                 "cache_read_input_tokens": context - 1002, "output_tokens": 50}
        lines = [json.dumps({"type": "user", "message": {"content": "x" * 100}}),
                 json.dumps({"type": "assistant", "message": {"usage": usage}}),
                 json.dumps({"type": "user", "message": {"content": [{"type": "tool_result"}]}})]
        (self.subagents / f"agent-{agent_id}.jsonl").write_text("\n".join(lines) + "\n")

    def run(self, agent_id=None, agent_type=None, cwd=None, raw=None):
        data = {"hook_event_name": "PostToolUse", "session_id": self.session,
                "transcript_path": str(self.sessions / f"{self.session}.jsonl"),
                "cwd": str(cwd or self.project), "tool_name": "Bash"}
        if agent_id:
            data["agent_id"] = agent_id
            data["agent_type"] = agent_type
        env = dict(os.environ, PIA_STATE_DIR=str(self.state))
        p = subprocess.run([sys.executable, str(HOOK)], input=(raw if raw is not None else json.dumps(data)).encode(),
                           capture_output=True, env=env, timeout=10)
        assert p.returncode == 0, p.stderr
        out = p.stdout.decode().strip()
        return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else None


def test_implementer_over_cap_is_told_once_then_again_at_125():
    w = World()
    w.agent("aimplementer-020-1-1-abc", "implementer-020-1-1", 210_000)
    text = w.run("aimplementer-020-1-1-abc", "implementer-020-1-1")
    assert text and "210k" in text and "200k cap for implementers" in text and "CONTEXT FULL" in text, text
    assert w.run("aimplementer-020-1-1-abc", "implementer-020-1-1") is None
    w.agent("aimplementer-020-1-1-abc", "implementer-020-1-1", 260_000)
    second = w.run("aimplementer-020-1-1-abc", "implementer-020-1-1")
    assert second and second.startswith("Second notice."), second
    w.agent("aimplementer-020-1-1-abc", "implementer-020-1-1", 400_000)
    assert w.run("aimplementer-020-1-1-abc", "implementer-020-1-1") is None


def test_under_cap_says_nothing():
    w = World()
    w.agent("aimplementer-020-abc", "implementer-020", 199_000)
    assert w.run("aimplementer-020-abc", "implementer-020") is None


def test_helper_of_an_implementer():
    w = World()
    w.agent("a48934dd8bedf320e", "general-purpose", 205_000, parent="aimplementer-018-6-1-74c847a64b958787")
    text = w.run("a48934dd8bedf320e", "general-purpose")
    assert text and "cap for helpers" in text, text


def test_named_helper():
    w = World()
    w.agent("ahelper-013-web-1", "helper-013-web", 205_000)
    assert "cap for helpers" in (w.run("ahelper-013-web-1", "helper-013-web") or "")


def test_scouts_their_helpers_and_the_lead_are_left_alone():
    w = World()
    w.agent("ascout-020-x", "scout-020", 350_000)
    assert w.run("ascout-020-x", "scout-020") is None
    w.agent("ascout-reviewer-020-x", "scout-reviewer-020", 350_000)
    assert w.run("ascout-reviewer-020-x", "scout-reviewer-020") is None
    w.agent("aexplore1", "Explore", 350_000, parent="ascout-020-x")
    assert w.run("aexplore1", "Explore") is None
    assert w.run() is None  # no agent_id: the lead's own tool call


def test_outside_a_pia_project_nothing_happens():
    w = World()
    w.agent("aimplementer-020-abc", "implementer-020", 300_000)
    elsewhere = w.tmp / "other"
    elsewhere.mkdir()
    assert w.run("aimplementer-020-abc", "implementer-020", cwd=elsewhere) is None


def test_cap_from_config():
    w = World({"compact": 400000, "cap": {"implementer": 300000}})
    w.agent("aimplementer-020-abc", "implementer-020", 250_000)
    assert w.run("aimplementer-020-abc", "implementer-020") is None
    w.agent("aimplementer-020-abc", "implementer-020", 310_000)
    assert "300k cap" in (w.run("aimplementer-020-abc", "implementer-020") or "")


def test_bad_input_never_fails():
    w = World()
    assert w.run(raw="not json") is None
    assert w.run(raw="") is None
    assert w.run("amissing", "implementer-001") is None  # no transcript on disk


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"ok   {name}")
        except AssertionError as error:
            failed += 1
            print(f"FAIL {name}: {error}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
