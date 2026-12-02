#!/usr/bin/env python3
"""Decision IDs (D-NNN) and work numbers (NNN-slug) that never collide across branches and worktrees.

`.pia/` lives in git, and branches can stay apart for months. So each branch continues its own order
(the highest number in this checkout + 1), and skips every number already used somewhere else:
in the other worktrees of the repo (their files, committed or not) and in every local and
remote-tracking branch (as fresh as the last fetch; nothing here touches the network).
Without git, only this checkout counts, as before.

    ids.py decisions <project root> [count]   the next decision numbers, one per line (writes nothing)
    ids.py work <project root>                the next repo work number
    ids.py lock <project root>                the decision ID lock every worktree shares
    ids.py used <project root>                decision and work numbers used elsewhere (to check by hand)
"""
import glob
import os
import re
import subprocess
import sys

DECISION = re.compile(r"D-(\d{3,})")
WORK = re.compile(r"^(\d{3,})-")
COMMENT = re.compile(r"<!--.*?-->", re.S)


def git(root, *args, data=None):
    """stdout of a git command in root (bytes), or None when git is missing or fails."""
    try:
        p = subprocess.run(["git", "-C", root, *args], input=data, capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def toplevel(root):
    out = git(root, "rev-parse", "--show-toplevel")
    return os.path.realpath(out.decode().strip()) if out and out.strip() else None


def common_dir(root):
    out = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return out.decode().strip() if out and out.strip() else None


def prefix(root):
    """Where the project sits inside its repo ("" when it is the repo's top level), or None without git."""
    top = toplevel(root)
    if not top:
        return None
    rel = os.path.relpath(os.path.realpath(root), top)
    return "" if rel == "." else rel


def worktrees(root):
    """Every usable worktree of root's repo: [{"path", "branch", "current"}]. Empty without git.
    "path" is the project's folder in that worktree (the same place relative to the repo's top level)."""
    top, rel = toplevel(root), prefix(root)
    out = git(root, "worktree", "list", "--porcelain")
    if not top or out is None:
        return []
    found = []
    for block in out.decode(errors="replace").strip().split("\n\n"):
        info = {}
        for line in block.split("\n"):
            key, _, value = line.partition(" ")
            info[key] = value
        path = info.get("worktree")
        if not path or "bare" in info or "prunable" in info or not os.path.isdir(path):
            continue
        branch = info.get("branch", "")
        branch = branch[len("refs/heads/"):] if branch.startswith("refs/heads/") else ("(detached)" if "detached" in info else branch)
        path = os.path.realpath(path)
        found.append({"path": os.path.join(path, rel) if rel else path, "branch": branch, "current": path == top})
    return found


def branch_of(root):
    for w in worktrees(root):
        if w["current"]:
            return w["branch"]
    return ""


def decision_files(root):
    pia = os.path.join(root, ".pia")
    return [os.path.join(pia, "DECISIONS.md")] + sorted(glob.glob(os.path.join(pia, "work", "*", "decisions.md")))


def decisions_in(text):
    return {int(n) for n in DECISION.findall(COMMENT.sub("", text))}


def decisions_in_checkout(root):
    used = set()
    for path in decision_files(root):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                used |= decisions_in(f.read())
        except OSError:
            pass
    return used


def works_in_checkout(root):
    base = os.path.join(root, ".pia", "work")
    names = os.listdir(base) if os.path.isdir(base) else []
    return {int(WORK.match(n).group(1)) for n in names if WORK.match(n) and os.path.isdir(os.path.join(base, n))}


def refs(root):
    out = git(root, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes")
    return [r for r in out.decode().split("\n") if r and not r.endswith("/HEAD")] if out else []


def grep_files(root, refnames, pathspecs):
    """The "<ref>:<path>" of every file matching pathspecs in any of refnames (one git grep)."""
    if not refnames:
        return []
    out = git(root, "grep", "-l", "-I", "--full-name", "-e", "", *refnames, "--", *pathspecs)
    return [l for l in out.decode(errors="replace").split("\n") if l] if out else []


def decisions_in_refs(root, refnames):
    # Pathspecs are relative to root, so a project below the repo's top level works too.
    specs = grep_files(root, refnames, [".pia/DECISIONS.md", ".pia/work/*/decisions.md"])
    if not specs:
        return set()
    # The same file is usually identical in many branches: read each distinct blob once.
    checks = git(root, "cat-file", "--batch-check", data=("\n".join(specs) + "\n").encode())
    lines = [l.split() for l in checks.decode(errors="replace").split("\n")] if checks else []
    oids = sorted({p[0] for p in lines if len(p) == 3 and p[1] == "blob"})
    if not oids:
        return set()
    blob = git(root, "cat-file", "--batch", data=("\n".join(oids) + "\n").encode())
    used, i = set(), 0
    while blob and i < len(blob):
        nl = blob.index(b"\n", i)
        header = blob[i:nl].split()
        size = int(header[2]) if len(header) == 3 else 0
        used |= decisions_in(blob[nl + 1:nl + 1 + size].decode("utf-8", errors="replace"))
        i = nl + 1 + size + 1
    return used


def works_in_refs(root, refnames):
    used = set()
    for spec in grep_files(root, refnames, [".pia/work/*"]):
        m = re.match(r"^[^:]*:(?:.*/)?\.pia/work/(\d{3,})-[^/]*/", spec)
        if m:
            used.add(int(m.group(1)))
    return used


def used_elsewhere(root):
    """(decision numbers, work numbers) used in other worktrees and in every branch. Empty without git."""
    decisions, works = set(), set()
    for w in worktrees(root):
        if not w["current"]:
            decisions |= decisions_in_checkout(w["path"])
            works |= works_in_checkout(w["path"])
    names = refs(root)
    decisions |= decisions_in_refs(root, names)
    works |= works_in_refs(root, names)
    return decisions, works


def following(local_max, used, count):
    """count numbers after local_max, skipping every number in used."""
    out, n = [], local_max
    while len(out) < count:
        n += 1
        if n not in used:
            out.append(n)
    return out


def next_decisions(root, count=1):
    root = os.path.realpath(root)
    local = decisions_in_checkout(root)
    used = used_elsewhere(root)[0]
    return following(max(local, default=0), used, count)


def next_work(root):
    root = os.path.realpath(root)
    return following(max(works_in_checkout(root), default=0), used_elsewhere(root)[1], 1)[0]


def lock_path(root):
    common = common_dir(root)
    return os.path.join(common, "pia-decision-id.lock") if common else os.path.join(root, ".pia", ".decision-id.lock")


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    cmd, root = argv[1], argv[2]
    if cmd == "decisions":
        count = int(argv[3]) if len(argv) > 3 else 1
        for n in next_decisions(root, count):
            print(n)
    elif cmd == "work":
        print(next_work(root))
    elif cmd == "lock":
        print(lock_path(root))
    elif cmd == "used":
        decisions, works = used_elsewhere(os.path.realpath(root))
        print("decisions:", " ".join(str(n) for n in sorted(decisions)))
        print("works:", " ".join(str(n) for n in sorted(works)))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
