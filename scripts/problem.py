#!/usr/bin/env python3
"""Report something broken in a work's task or environment, while nobody is watching.

    python3 problem.py report <work folder> "<what is broken>" --by <your name>
    python3 problem.py list <work folder>
    python3 problem.py resolve <work folder> <n> ["<how>"]

For any agent of a work, when the task or its environment looks broken and you can't fix it from
where you are: a credential that is refused, a file or service the task needs that doesn't exist, a
tool that fails without saying why, an instruction that contradicts the code. Say what is broken and
where, never a secret value or a file's contents.

Reports go to `<work>/problems.json`. The same text reported again is counted, not repeated. The
human gets a notification for the first report of each problem, and the lead session's band shows
the open ones. The lead resolves a problem once it is handled (fixed, worked around, or decided).

`report` always answers with the same line: the report was recorded and nobody will answer during
the run. Carry on with what you can.
"""
import json
import os
import subprocess
import sys
import time

ACK = "Recorded. Nobody will answer this during the run: carry on with what you can, and decide around it if you must."


def path(work):
    return os.path.join(work, "problems.json")


def load(work):
    try:
        with open(path(work), encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save(work, items):
    tmp = path(work) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path(work))


def now():
    return time.strftime("%Y-%m-%d %H:%M")


def report(work, what, by):
    what = " ".join(what.split())[:300]
    items = load(work)
    for it in items:
        if it.get("open") and it.get("what", "").lower() == what.lower():
            it["count"] = it.get("count", 1) + 1
            it["last"] = now()
            if by and by not in it.get("by", []):
                it.setdefault("by", []).append(by)
            save(work, items)
            return ACK
    n = max([it.get("n", 0) for it in items] + [0]) + 1
    items.append({"n": n, "what": what, "by": [by] if by else [], "since": now(), "last": now(), "count": 1, "open": True})
    save(work, items)
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        subprocess.run([sys.executable, os.path.join(here, "notify.py"), work, "problem", what],
                       timeout=10, capture_output=True)
    except Exception:
        pass
    return ACK


def resolve(work, n, how=""):
    items = load(work)
    for it in items:
        if it.get("n") == n:
            it["open"] = False
            it["resolved"] = now()
            if how:
                it["how"] = how
            save(work, items)
            return f"Problem {n} resolved."
    return f"No problem {n}."


def open_problems(work):
    """What the band shows: the open problems, newest first."""
    return sorted([it for it in load(work) if it.get("open")], key=lambda it: it.get("last", ""), reverse=True)


def main(argv):
    if len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    cmd, work = argv[1], argv[2]
    if not os.path.isdir(work):
        print(f"No work folder at {work}", file=sys.stderr)
        return 1
    if cmd == "report" and len(argv) >= 4:
        by = argv[argv.index("--by") + 1] if "--by" in argv and argv.index("--by") + 1 < len(argv) else ""
        print(report(work, argv[3], by))
    elif cmd == "list":
        for it in load(work):
            mark = "open" if it.get("open") else "resolved"
            times = f" ×{it['count']}" if it.get("count", 1) > 1 else ""
            print(f"{it['n']}. [{mark}] {it['what']}{times} · {', '.join(it.get('by', []))} · {it.get('since', '')}")
    elif cmd == "resolve" and len(argv) >= 4:
        print(resolve(work, int(argv[3]), argv[4] if len(argv) > 4 else ""))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
