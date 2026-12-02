#!/usr/bin/env python3
"""The round's list: every item of a test round with its state, so the band, the report and the
next round all read the same thing instead of the human asking "¿cómo va?".

    round.py open <work> <R>                      start round R's list (the previous one is archived)
    round.py add <work> <n> "<title>"              add item n (its number in talk.md), state todo
    round.py set <work> <n> todo|doing|done|dropped [--by <agent>]
    round.py ask <work> <n> "<question>"          item n waits on the human (notifies them)
    round.py installed <work> "<where>"           the round is installed and ready to test (notifies)
    round.py note <work> "<one line>"             a short line the band shows (e.g. "e2e running"); "" clears
    round.py show <work> [--json]                 the list, counts and the rough time left

The list lives in <work>/round.json; finished rounds in <work>/rounds/<R>.json. Titles are short
(under 60 characters) and in the human's language: the band shows them as they are.
"""
import datetime
import fcntl
import json
import os
import statistics
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STATES = ("todo", "doing", "done", "ask", "dropped")


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def parse(stamp):
    try:
        return datetime.datetime.strptime(stamp, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def path(work):
    return os.path.join(work, "round.json")


def load(work):
    try:
        with open(path(work), encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except (OSError, ValueError):
        pass
    return None


def save(work, data):
    fd, tmp = tempfile.mkstemp(dir=work, prefix=".round-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path(work))


class Locked:
    """One writer at a time: the lead and the implementer both touch the list."""

    def __init__(self, work):
        self.file = os.path.join(work, ".round.lock")

    def __enter__(self):
        self.fd = open(self.file, "w")
        fcntl.flock(self.fd, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        fcntl.flock(self.fd, fcntl.LOCK_UN)
        self.fd.close()


def state_json(work):
    try:
        with open(os.path.join(work, "state.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def notify(work, kind, body):
    try:
        subprocess.Popen([sys.executable, os.path.join(HERE, "notify.py"), work, kind, body],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def item(data, n):
    for it in data.get("items", []):
        if it.get("n") == n:
            return it
    return None


def per_item_minutes(work):
    """Minutes per item in past rounds: (last item done − round opened) / items done, the median of rounds."""
    folder = os.path.join(work, "rounds")
    rates = []
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    r = json.load(f)
            except (OSError, ValueError):
                continue
            opened = parse(r.get("opened"))
            done = [parse(i.get("updated")) for i in r.get("items", []) if i.get("state") == "done"]
            done = [d for d in done if d]
            if opened and len(done) >= 3:
                span = (max(done) - opened).total_seconds() / 60
                if span > 0:
                    rates.append(span / len(done))
    return statistics.median(rates) if rates else None


def summary(work):
    data = load(work)
    if not data:
        return None
    items = data.get("items", [])
    live = [i for i in items if i.get("state") != "dropped"]
    left = [i for i in live if i.get("state") in ("todo", "doing", "ask")]
    eta = None
    rate = per_item_minutes(work)
    if rate and left and not data.get("installed"):
        eta = max(5, int(round(rate * len(left) / 5.0)) * 5)
    return {
        "round": data.get("round", 0),
        "opened": data.get("opened", ""),
        "total": len(live),
        "done": sum(1 for i in live if i.get("state") == "done"),
        "doing": [{"n": i["n"], "title": i.get("title", ""), "by": i.get("by", ""), "since": i.get("updated", "")}
                  for i in live if i.get("state") == "doing"],
        "ask": [{"n": i["n"], "title": i.get("title", ""), "question": i.get("question", ""), "since": i.get("updated", "")}
                for i in live if i.get("state") == "ask"],
        "items": [{"n": i["n"], "title": i.get("title", ""), "state": i.get("state", "todo"), "by": i.get("by", "")} for i in items],
        "installed": data.get("installed"),
        "note": data.get("note", ""),
        "eta_minutes": eta,
    }


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    cmd, work, rest = argv[1], os.path.abspath(argv[2]), argv[3:]
    if not os.path.isfile(os.path.join(work, "state.json")):
        sys.exit(f"round: {work} is not a work folder (no state.json)")

    if cmd == "show":
        s = summary(work)
        if "--json" in rest:
            print(json.dumps(s, ensure_ascii=False))
            return
        if not s:
            print("no round list")
            return
        print(f"Round {s['round']} · {s['done']}/{s['total']} done"
              + (f" · ~{s['eta_minutes']} min left" if s["eta_minutes"] else "")
              + (f" · installed {s['installed']['at']} ({s['installed']['where']})" if s["installed"] else ""))
        marks = {"todo": " ", "doing": "~", "done": "x", "ask": "?", "dropped": "-"}
        for i in s["items"]:
            print(f"[{marks.get(i['state'], ' ')}] {i['n']:>3} {i['title']}" + (f"  ({i['by']})" if i["by"] else ""))
        return

    with Locked(work):
        data = load(work)
        if cmd == "open":
            r = int(rest[0]) if rest else int(state_json(work).get("round", 0) or 0)
            if data and data.get("round") != r and data.get("items"):
                os.makedirs(os.path.join(work, "rounds"), exist_ok=True)
                with open(os.path.join(work, "rounds", f"{data.get('round', 0)}.json"), "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=1)
            if not data or data.get("round") != r:
                data = {"round": r, "opened": now(), "items": [], "installed": None, "note": ""}
            save(work, data)
            print(f"round {r} list open")
            return
        if not data:
            sys.exit("round: no list yet (round.py open <work> <R> first)")
        if cmd == "add" and len(rest) >= 2:
            n = int(rest[0])
            it = item(data, n)
            if it:
                it["title"] = rest[1]
            else:
                data["items"].append({"n": n, "title": rest[1], "state": "todo", "by": "", "updated": now()})
                data["items"].sort(key=lambda i: i["n"])
            data["installed"] = None
        elif cmd == "set" and len(rest) >= 2:
            n, st = int(rest[0]), rest[1]
            if st not in STATES or st == "ask":
                sys.exit(f"round: state must be one of todo, doing, done, dropped (ask: round.py ask)")
            it = item(data, n)
            if not it:
                sys.exit(f"round: no item {n}")
            it["state"], it["updated"] = st, now()
            if "--by" in rest:
                it["by"] = rest[rest.index("--by") + 1]
            it.pop("question", None)
            if st in ("todo", "doing"):
                data["installed"] = None
        elif cmd == "ask" and len(rest) >= 2:
            n = int(rest[0])
            it = item(data, n)
            if not it:
                sys.exit(f"round: no item {n}")
            it["state"], it["question"], it["updated"] = "ask", rest[1], now()
            notify(work, "question", f"{n} · {rest[1]}")
        elif cmd == "installed" and rest:
            data["installed"] = {"at": now()[11:], "where": rest[0]}
            notify(work, "installed", rest[0])
        elif cmd == "note":
            data["note"] = " ".join((rest[0] if rest else "").split())[:120]
        else:
            sys.exit(__doc__)
        save(work, data)
    print("ok")


if __name__ == "__main__":
    main(sys.argv)
