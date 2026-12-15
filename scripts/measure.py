#!/usr/bin/env python3
"""What a PIA work cost, read from Claude Code's transcripts.

    python3 scripts/measure.py <project root> [work ids…] [--json out.json]

For each work: model turns and tool calls per role, tokens (fresh input,
cache writes, cache reads, output), an estimated cost, how many times a
scout asked for review, how many agents were replaced (attempt 2 or later:
context full, stuck or stopped) and short status messages sent to the lead. Run it before and after a change to PIA and compare.

Where things come from:
- the lead: `state.json` → `lead_session`, the session's own turns
  (a session that led several works is split at each work's `created` time);
- teammates: `<session>/subagents/agent-a<name>-<hex>.jsonl`, matched to the
  work by the `-NNN` in their name;
- helpers: `agent-a<hex>.jsonl` with a `.meta.json` whose `parentAgentId`
  names a teammate (or another helper) of the work.

Cost is an estimate at Opus 5.5 list prices: input $4, output $20, cache
reads $0.20, cache writes $5 (5 min) / $8 (1 h) per million tokens.
"""
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime

PRICE = {"in": 4.0, "out": 20.0, "read": 0.20, "w5m": 5.0, "w1h": 8.0}
ROLE_RE = re.compile(r"^agent-a((?:scout-reviewer|scout|implementer|lead|reviewer)[a-z-]*?)-(\d{3})((?:-\d+)*)-[0-9a-f]+\.jsonl$")
PROTOCOL = ("READY FOR REVIEW", "APPROVED", "IMPLEMENTATION DONE", "CONTEXT FULL", "STEP DONE", "PROBLEM")


def transcripts_dir(root):
    return os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(root)))


def parse_time(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def read_turns(path, sidechain=None):
    """Assistant turns, deduplicated by message id: (time, usage, tool_uses)."""
    seen = {}
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return []
    with f:
        for line in f:
            if '"assistant"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") != "assistant":
                continue
            if sidechain is not None and bool(d.get("isSidechain")) != sidechain:
                continue
            m = d.get("message") or {}
            mid = m.get("id") or d.get("uuid")
            tools = [c for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"]
            prev = seen.get(mid)
            entry = prev or {"t": parse_time(d.get("timestamp", "")), "usage": {}, "tools": []}
            entry["usage"] = m.get("usage") or entry["usage"]
            entry["tools"] = entry["tools"] + tools
            seen[mid] = entry
    return list(seen.values())


def blank():
    return defaultdict(float)


def add(acc, turns):
    for t in turns:
        u = t["usage"] or {}
        cc = u.get("cache_creation") or {}
        w1h = cc.get("ephemeral_1h_input_tokens", 0) or 0
        w5m = cc.get("ephemeral_5m_input_tokens", 0) or 0
        if not cc:
            w5m = u.get("cache_creation_input_tokens", 0) or 0
        acc["turns"] += 1
        acc["tool_calls"] += len(t["tools"])
        acc["input"] += u.get("input_tokens", 0) or 0
        acc["cache_write"] += w1h + w5m
        acc["cache_read"] += u.get("cache_read_input_tokens", 0) or 0
        acc["output"] += u.get("output_tokens", 0) or 0
        acc["cost"] += (
            (u.get("input_tokens", 0) or 0) * PRICE["in"]
            + (u.get("output_tokens", 0) or 0) * PRICE["out"]
            + (u.get("cache_read_input_tokens", 0) or 0) * PRICE["read"]
            + w5m * PRICE["w5m"]
            + w1h * PRICE["w1h"]
        ) / 1e6
        for tool in t["tools"]:
            if tool.get("name") != "SendMessage":
                continue
            inp = tool.get("input") or {}
            text = json.dumps(inp.get("message", ""), ensure_ascii=False)
            if "READY FOR REVIEW" in text:
                acc["review_requests"] += 1
            to = str(inp.get("to", ""))
            if to.startswith("lead") or to in ("team-lead", "main"):
                if len(text) < 400 and not any(p in text for p in PROTOCOL):
                    acc["status_msgs"] += 1


def work_windows(root):
    """work id → (lead session, start, end) with end = next work on the same session."""
    base = os.path.join(root, ".pia", "work")
    works = {}
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name, "state.json")
        if not os.path.isfile(p):
            continue
        try:
            st = json.load(open(p))
        except ValueError:
            continue
        created = st.get("created")
        start = datetime.strptime(created, "%Y-%m-%d %H:%M").timestamp() if created else 0
        works[name[:3]] = {"name": name, "session": st.get("lead_session"), "start": start, "end": float("inf")}
    by_session = defaultdict(list)
    for wid, w in works.items():
        by_session[w["session"]].append(wid)
    for ids in by_session.values():
        ids.sort(key=lambda i: works[i]["start"])
        for a, b in zip(ids, ids[1:]):
            works[a]["end"] = works[b]["start"]
    return works


def measure(root, wanted):
    tdir = transcripts_dir(root)
    works = work_windows(root)
    wanted = wanted or sorted(works)
    out = {}
    # Teammates and helpers across every session of the project.
    owner = {}  # agent id → work id
    files = []  # (work id or None, role, path, parent id)
    for sess in os.listdir(tdir):
        sub = os.path.join(tdir, sess, "subagents")
        if not os.path.isdir(sub):
            continue
        for fn in os.listdir(sub):
            if not fn.endswith(".jsonl"):
                continue
            path = os.path.join(sub, fn)
            aid = fn[len("agent-"):-len(".jsonl")]
            m = ROLE_RE.match(fn)
            if m:
                role = re.sub(r"-\d.*$", "", m.group(1))
                owner[aid] = m.group(2)
                nums = [int(x) for x in m.group(3).split("-") if x]
                # <role>-NNN-<round>-<attempt>: attempt 2+ replaced an agent (context full, stuck or stopped).
                files.append((m.group(2), role + ("#replacement" if len(nums) == 2 and nums[1] > 1 else ""), path, None))
            else:
                meta = {}
                mp = path[: -len(".jsonl")] + ".meta.json"
                if os.path.isfile(mp):
                    try:
                        meta = json.load(open(mp))
                    except ValueError:
                        pass
                files.append((None, "helper", path, meta.get("parentAgentId")))
    # Resolve helpers through their parents (helpers of helpers too).
    for _ in range(3):
        for i, (wid, role, path, parent) in enumerate(files):
            if wid is None and parent in owner:
                aid = os.path.basename(path)[len("agent-"):-len(".jsonl")]
                owner[aid] = owner[parent]
                files[i] = (owner[parent], role, path, parent)

    for wid in wanted:
        w = works.get(wid)
        if not w:
            continue
        roles = defaultdict(blank)
        agents = defaultdict(int)
        if w["session"]:
            lead = [t for t in read_turns(os.path.join(tdir, w["session"] + ".jsonl"), sidechain=False)
                    if t["t"] is None or w["start"] <= t["t"] < w["end"]]
            add(roles["lead"], lead)
            agents["lead"] = 1
        for fwid, role, path, _ in files:
            if fwid == wid:
                base_role, _, replaced = role.partition("#")
                add(roles[base_role], read_turns(path))
                agents[base_role] += 1
                if replaced:
                    agents["replacements"] = agents.get("replacements", 0) + 1
        total = blank()
        for acc in roles.values():
            for k, v in acc.items():
                total[k] += v
        out[wid] = {"name": w["name"], "agents": dict(agents),
                    "roles": {r: dict(a) for r, a in roles.items()}, "total": dict(total)}
    return out


def fmt(n):
    return f"{n/1e6:.1f}M" if n >= 1e6 else f"{n/1e3:.0f}k" if n >= 1e3 else f"{n:.0f}"


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    jpath = None
    if "--json" in argv:
        jpath = argv[argv.index("--json") + 1]
        args.remove(jpath)
    if not args:
        print(__doc__)
        return 2
    res = measure(args[0], args[1:])
    print("| Work | Agents | Turns | Tool calls | Cache read | Cache write | Output | Est. cost | Reviews asked by scouts | Replaced agents | Status msgs |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for wid, r in res.items():
        t = r["total"]
        print(f"| {r['name']} | {sum(v for k, v in r['agents'].items() if k != 'replacements')} | {t.get('turns',0):.0f} | {t.get('tool_calls',0):.0f} | "
              f"{fmt(t.get('cache_read',0))} | {fmt(t.get('cache_write',0))} | {fmt(t.get('output',0))} | "
              f"${t.get('cost',0):.0f} | {r['roles'].get('scout',{}).get('review_requests',0):.0f} | {r['agents'].get('replacements',0)} | {t.get('status_msgs',0):.0f} |")
    if jpath:
        with open(jpath, "w") as f:
            json.dump(res, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
