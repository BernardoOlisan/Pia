#!/usr/bin/env python3
"""UserPromptSubmit hook: refuse a prompt that carries an API key or a private key.

Keys pasted into a prompt end up in the transcript and in ~/.claude/history.jsonl. This hook stops the
prompt before Claude sees it and tells the human to keep the key in 1Password and pass an op://
reference through `op run` instead. The key is never echoed back: at most its first 6 characters.

Contract (https://code.claude.com/docs/en/hooks, UserPromptSubmit): stdin is JSON with `prompt`;
to block, print {"decision": "block", "reason": ...} on stdout and exit 0. `suppressOriginalPrompt`
keeps the prompt (and so the key) out of the block message. The docs warn the prompt can still reach
the transcript and the prompt history on disk: blocking doesn't keep a secret off disk.

Any internal error lets the prompt through silently (exit 0, no output): this guard must never be the
reason the human can't type.
"""
import json
import os
import re
import sys

# Left boundary: not glued to a preceding letter, digit, _ or - (so "task-..." isn't a "sk-" key).
B = r"(?<![A-Za-z0-9_-])"

PATTERNS = [
    ("OpenRouter", B + r"sk-or-v1-[A-Za-z0-9]{20,}"),
    ("Anthropic", B + r"sk-ant-[A-Za-z0-9_-]{20,}"),
    ("OpenAI", B + r"sk-proj-[A-Za-z0-9_-]{20,}"),
    ("API", B + r"sk-[A-Za-z0-9_-]{32,}"),
    ("GitHub", B + r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}"),
    ("GitHub", B + r"github_pat_[A-Za-z0-9_]{30,}"),
    ("AWS", B + r"AKIA[0-9A-Z]{16}(?![0-9A-Z])"),
    ("Slack", B + r"xox[abposr]-[A-Za-z0-9-]{10,}"),
    ("Google", B + r"AIza[0-9A-Za-z_-]{35}"),
    ("Stripe", B + r"(?:sk|rk)_live_[A-Za-z0-9]{16,}"),
    ("private key", r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"),
]

# op://vault/item/field references are what we want people to paste: drop them before scanning.
OP_REF = re.compile(r"op://\S+")

TEXT = {
    "en": (
        "PIA stopped this prompt: it contains {what} ({preview}). It was not sent to Claude.\n"
        "Keys pasted into a prompt end up in the transcript and in ~/.claude/history.jsonl.\n"
        "Put the key in 1Password, write its op:// reference in the .env (e.g. OPENROUTER_API_KEY=op://Vault/Item/credential), "
        "and run the command through `op run --env-file=.env -- <command>`. "
        "Then send the prompt again without the key.\n"
        "If this key was real, consider rotating it: it may already be on disk in your prompt history."
    ),
    "es": (
        "PIA detuvo este mensaje: contiene {what} ({preview}). No se envió a Claude.\n"
        "Las claves pegadas en un mensaje quedan en la transcripción y en ~/.claude/history.jsonl.\n"
        "Guarda la clave en 1Password, pon su referencia op:// en el .env (p. ej. OPENROUTER_API_KEY=op://Vault/Item/credential) "
        "y ejecuta el comando con `op run --env-file=.env -- <comando>`. "
        "Luego vuelve a enviar el mensaje sin la clave.\n"
        "Si la clave era real, considera rotarla: puede que ya esté en disco en tu historial de mensajes."
    ),
}

WHAT = {
    "en": lambda kind, n: ("a private key" if kind == "private key" else f"a {kind} key") + (f" and {n - 1} more" if n > 1 else ""),
    "es": lambda kind, n: ("una clave privada" if kind == "private key" else f"una clave de {kind}") + (f" y {n - 1} más" if n > 1 else ""),
}


def language():
    try:
        with open(os.path.join(os.path.expanduser("~"), ".pia", "config.json"), encoding="utf-8") as f:
            lang = str(json.load(f).get("language", ""))
    except Exception:
        lang = ""
    return "es" if lang.lower().startswith("es") else "en"


def find(prompt):
    text = OP_REF.sub(" ", prompt)
    hits = []
    for kind, pattern in PATTERNS:
        for m in re.finditer(pattern, text):
            if not any(m.start() < e and s < m.end() for s, e, _, _ in hits):
                hits.append((m.start(), m.end(), kind, m.group(0)))
    hits.sort()
    return hits


def main():
    data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
    prompt = data.get("prompt") if isinstance(data, dict) else None
    if not isinstance(prompt, str) or not prompt:
        return
    hits = find(prompt)
    if not hits:
        return
    lang = language()
    _, _, kind, value = hits[0]
    preview = value[:6] + "…"
    reason = TEXT[lang].format(what=WHAT[lang](kind, len(hits)), preview=preview)
    out = {
        "decision": "block",
        "reason": reason,
        "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "suppressOriginalPrompt": True},
    }
    sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.flush()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        pass
    sys.exit(0)
