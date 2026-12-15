#!/usr/bin/env python3
"""Where a project's works live, so every script and hook finds the same ones.

A project has two kinds of work:
  - **repo** works, in `<project>/.pia/work/<id>/`, committed with the project;
  - **disposable** works, in `~/.pia/disposable/<project key>/<id>/`, outside the repo, never committed.

    works.py root [dir]                 the project root for a folder (git top level, else the folder)
    works.py disposable-home [root]     where this project's disposable works live
    works.py list [root]                one JSON object per work: dir, id, kind, title, phase, round, mode, lead_session,
                                        and for repo works branch and worktree (works open in other worktrees of the repo too)
    works.py lead <session id> [root]   the works this session leads that are not done, same format
    works.py next-id <slug> [root] [--disposable]   the folder a new work should get, e.g. .../003-export-pdf
    works.py resume <session id> [root] what a lead (or its teammates) needs after a compaction
"""
import json
import os
import re
import subprocess
import sys

import ids

HOME = os.environ.get("PIA_HOME") or os.path.join(os.path.expanduser("~"), ".pia")


def project_root(start=None):
    start = os.path.abspath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    try:
        top = subprocess.run(["git", "-C", start, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        if top:
            return os.path.realpath(top)
    except (OSError, subprocess.SubprocessError):
        pass
    return os.path.realpath(start)


def project_key(root):
    """The same key Claude Code uses for its own per-project folders: the path, with every other character a dash."""
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(root))


def disposable_home(root):
    return os.path.join(HOME, "disposable", project_key(root))


def work_dirs(root):
    found = []
    for base, kind in ((os.path.join(root, ".pia", "work"), "repo"), (disposable_home(root), "disposable")):
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            d = os.path.join(base, name)
            if os.path.isfile(os.path.join(d, "state.json")):
                found.append((d, kind))
    return found


def all_works(root):
    return [d for d, _ in work_dirs(root)]


def describe(d, kind):
    try:
        with open(os.path.join(d, "state.json"), encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        state = {}
    return {
        "dir": d,
        "id": state.get("id") or os.path.basename(d),
        "kind": state.get("kind") or kind,
        "title": state.get("title", ""),
        "phase": state.get("phase", ""),
        "round": state.get("round", 0),
        "mode": state.get("mode", ""),
        "lead_session": state.get("lead_session", ""),
        "now": now_fields(os.path.join(d, "log.md")),
        "agents": agent_logs(d),
        "paused": state.get("paused") or "",
        "talk": state.get("talk", ""),
        "ledger": ledger(d),
        "steps": steps(d),
        "problems": problems(d),
    }


def problems(d):
    """The work's open problems (problem.py), newest first: [{n, what, count, since}]."""
    try:
        with open(os.path.join(d, "problems.json"), encoding="utf-8") as f:
            items = json.load(f)
    except (OSError, ValueError):
        return []
    open_ = [it for it in items if isinstance(it, dict) and it.get("open")]
    open_.sort(key=lambda it: it.get("last", ""), reverse=True)
    return [{"n": it.get("n"), "what": it.get("what", ""), "count": it.get("count", 1), "since": it.get("since", "")} for it in open_]


def ledger(d):
    """The current round's list, summarised (round.py), or None."""
    if not os.path.isfile(os.path.join(d, "round.json")):
        return None
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("pia_round", os.path.join(os.path.dirname(os.path.abspath(__file__)), "round.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.summary(d)
    except Exception:
        return None


def steps(d):
    """Checked and total lines of `## Steps` in the newest implementer log, while the work is being built."""
    logs = os.path.join(d, "logs")
    try:
        names = [n for n in os.listdir(logs) if n.startswith("implementer-") and n.endswith(".md")]
    except OSError:
        return None
    if not names:
        return None
    newest = max(names, key=lambda n: os.path.getmtime(os.path.join(logs, n)))
    done = total = 0
    on = False
    try:
        with open(os.path.join(logs, newest), encoding="utf-8") as f:
            for line in f:
                if line.startswith("## "):
                    on = line.strip() == "## Steps"
                    continue
                if on:
                    m = re.match(r"^\s*- \[( |x|X)\]", line)
                    if m:
                        total += 1
                        done += m.group(1) != " "
    except OSError:
        return None
    return {"done": done, "total": total} if total else None


def now_fields(path):
    """The `## Now` bullets of a log, as {label: value}."""
    out = {}
    for line in now_section(path):
        m = re.match(r"^- \*\*([^:*]+):\*\*\s*(.*)$", line)
        if m:
            out[m.group(1).strip().lower()] = m.group(2).strip()
    return out


def agent_logs(d):
    """Each agent's name, and what its own log's `## Now` says (doing, updated)."""
    logs = os.path.join(d, "logs")
    out = []
    if os.path.isdir(logs):
        for name in sorted(os.listdir(logs)):
            if name.endswith(".md"):
                now = now_fields(os.path.join(logs, name))
                out.append({"name": name[:-3], "doing": now.get("doing", ""), "updated": now.get("updated", "")})
    return out


def listing(root):
    """This checkout's works and disposable ones, then the repo works of the repo's other worktrees.
    Repo works carry the branch and worktree they live in."""
    trees = ids.worktrees(root)
    here = next((t for t in trees if t["current"]), {"path": root, "branch": ""})
    out = []
    for d, kind in work_dirs(root):
        w = describe(d, kind)
        if kind == "repo":
            w["branch"], w["worktree"] = here["branch"], here["path"]
        out.append(w)
    for t in trees:
        if not t["current"]:
            out = merge_worktree_works(out, t)
    return out


def merge_worktree_works(out, tree):
    """Add a worktree's repo works. Branches that share history carry the same work: the copy here wins,
    unless the other one's state.json differs and is newer (the work is moving over there)."""
    base = os.path.join(tree["path"], ".pia", "work")
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        d = os.path.join(base, name)
        if not os.path.isfile(os.path.join(d, "state.json")):
            continue
        w = describe(d, "repo")
        w["branch"], w["worktree"] = tree["branch"], tree["path"]
        same = [i for i, o in enumerate(out) if o["kind"] == "repo" and o["id"] == w["id"]]
        if not same:
            out.append(w)
        elif newer_and_different(d, out[same[0]]["dir"]):
            out[same[0]] = w
    return out


def newer_and_different(d, other):
    a, b = os.path.join(d, "state.json"), os.path.join(other, "state.json")
    try:
        with open(a, "rb") as f, open(b, "rb") as g:
            if f.read() == g.read():
                return False
        return os.path.getmtime(a) > os.path.getmtime(b)
    except OSError:
        return False


def next_id(slug, root, disposable):
    base = disposable_home(root) if disposable else os.path.join(root, ".pia", "work")
    highest = 0
    if os.path.isdir(base):
        for name in os.listdir(base):
            m = re.match(r"^(\d{3,})-", name)
            if m:
                highest = max(highest, int(m.group(1)))
    # A repo work also skips the numbers taken in other worktrees and branches.
    number = highest + 1 if disposable else ids.following(highest, ids.used_elsewhere(root)[1], 1)[0]
    slug = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-") or "work"
    return os.path.join(base, f"{number:03d}-{slug}")


def now_section(path):
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().split("\n")
    except OSError:
        return []
    out, on = [], False
    for line in lines:
        if line.strip() == "## Now":
            on = True
        elif on and line.startswith("## "):
            break
        if on:
            out.append(line)
    return out


def resume(session, root):
    led = [w for w in listing(root) if w["lead_session"] == session and w["phase"] not in ("done", "")]
    if not led:
        return
    print("PIA: context restored after compaction.")
    print("Before doing anything else: re-read PIA.md (\"All agents\" and your phase sections; .pia/PIA.md, "
          "or the plugin's templates/project/PIA.md for a disposable work), then the files below.")
    print("If you are a teammate (not the lead), also re-read your own log: logs/<your name>.md in the work folder.")
    for w in led:
        kind = " (disposable)" if w["kind"] == "disposable" else ""
        print()
        print(f"## Work {w['id']}{kind}: {w['title']}")
        print(f"phase: {w['phase']} · round: {w['round']} · mode: {w['mode']} · folder: {w['dir']}")
        for line in now_section(os.path.join(w["dir"], "log.md")):
            print(line)


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    cmd, args = argv[1], argv[2:]
    if cmd == "root":
        print(project_root(args[0] if args else None))
    elif cmd == "disposable-home":
        print(disposable_home(project_root(args[0] if args else None)))
    elif cmd == "list":
        for w in listing(project_root(args[0] if args else None)):
            print(json.dumps(w, ensure_ascii=False))
    elif cmd == "lead" and args:
        root = project_root(args[1] if len(args) > 1 else None)
        for w in listing(root):
            if w["lead_session"] == args[0] and w["phase"] not in ("done", ""):
                print(json.dumps(w, ensure_ascii=False))
    elif cmd == "_dirs-led-by" and args:
        # stdin: the output of `list`; prints the folders of the works this session leads (any phase).
        for line in sys.stdin:
            w = json.loads(line)
            if w["lead_session"] == args[0]:
                print(w["dir"])
    elif cmd == "_title":
        # stdin: a SessionStart or UserPromptSubmit hook input; prints the hook output naming the session.
        try:
            hook = json.load(sys.stdin)
        except ValueError:
            return
        root = project_root(args[0] if args else None)
        led = [w for w in listing(root) if w["lead_session"] == hook.get("session_id") and w["phase"] not in ("done", "")]
        if not led:
            return
        w = led[0]
        number = w["id"].split("-")[0]
        title = f"PIA disposable {number}" if w["kind"] == "disposable" else f"PIA lead {number}"
        if hook.get("session_title") == title:
            return
        event = hook.get("hook_event_name") or "UserPromptSubmit"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "sessionTitle": title}}))
    elif cmd == "resume" and args:
        resume(args[0], project_root(args[1] if len(args) > 1 else None))
    elif cmd == "next-id" and args:
        disposable = "--disposable" in args
        rest = [a for a in args if a != "--disposable"]
        print(next_id(rest[0], project_root(rest[1] if len(rest) > 1 else None), disposable))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
