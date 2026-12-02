#!/usr/bin/env python3
"""Tests for scripts/secret-guard.py. Run: python3 tests/secret-guard.test.py

Every fake key is assembled at runtime from pieces, so no whole key-shaped literal sits in this file
(and none of them is real). HOME points at a temp dir so the language comes from a config we write.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "..", "scripts", "secret-guard.py")


def fake(prefix, n, alphabet="AbCdEf0123"):
    return prefix + (alphabet * (n // len(alphabet) + 1))[:n]


def run(prompt, lang=None, raw=None):
    home = tempfile.mkdtemp()
    if lang:
        os.makedirs(os.path.join(home, ".pia"))
        with open(os.path.join(home, ".pia", "config.json"), "w") as f:
            json.dump({"language": lang}, f)
    env = dict(os.environ, HOME=home)
    stdin = raw if raw is not None else json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt})
    p = subprocess.run([sys.executable, GUARD], input=stdin.encode(), capture_output=True, env=env, timeout=10)
    return p.returncode, p.stdout.decode(), p.stderr.decode()


failures = 0


def check(name, prompt, block, lang=None, raw=None, contains=None):
    global failures
    code, out, err = run(prompt, lang, raw)
    ok = code == 0 and err == ""
    if block:
        try:
            d = json.loads(out)
            ok = ok and d.get("decision") == "block" and d["hookSpecificOutput"]["suppressOriginalPrompt"] is True
            reason = d.get("reason", "")
            # never echo the key: only the first 6 chars may appear
            if prompt:
                for word in prompt.split():
                    if len(word) > 12 and word[:7] in reason:
                        ok = False
            if contains:
                ok = ok and contains in reason
        except Exception:
            ok = False
    else:
        ok = ok and out == ""
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        failures += 1


S = "s" + "k"
cases_block = [
    ("OpenRouter", f"usa esta clave {fake(S + '-or-v1-', 64)} para el agente"),
    ("Anthropic", "key: " + fake(S + "-ant-api03-", 40)),
    ("OpenAI project", fake(S + "-proj-", 48)),
    ("generic sk-", "OPENAI=" + fake(S + "-", 40)),
    ("GitHub ghp_", fake("gh" + "p_", 36)),
    ("GitHub gho_", fake("gh" + "o_", 36)),
    ("GitHub fine-grained", fake("github" + "_pat_", 60)),
    ("AWS", "aws " + "AK" + "IA" + "ABCDEFGHIJ234567"),
    ("Slack", fake("xo" + "xb-", 30)),
    ("Google", fake("AI" + "za", 35)),
    ("Stripe secret", fake(S + "_live_", 24)),
    ("Stripe restricted", fake("r" + "k_live_", 24)),
    ("private key block", "-----BEGIN " + "OPENSSH PRIVATE" + " KEY-----\nabc\n-----END OPENSSH PRIVATE KEY-----"),
    ("RSA private key", "-----BEGIN RSA " + "PRIVATE KEY-----\nMIIE"),
    ("key at start of line in pasted block", "<pasted_content id=\"1\">\n" + fake(S + "-or-v1-", 64) + "\n</pasted_content id=\"1\">"),
]
for name, prompt in cases_block:
    check("blocks " + name, prompt, True)

check("Spanish message when language es-MX", "clave " + fake(S + "-or-v1-", 64), True, lang="es-MX", contains="No se envió a Claude")
check("English message when no config", "key " + fake(S + "-or-v1-", 64), True, contains="It was not sent to Claude")
check("shows only the first 6 chars", "key " + fake(S + "-or-v1-", 64), True, contains=S + "-or-…")

cases_allow = [
    ("op:// reference", "OPENROUTER_API_KEY=op://Private/OpenRouter/credential y corre con op run --env-file=.env"),
    ("op:// with key-like item name", "op://Private/" + fake(S + "-", 40) + "/credential"),
    ("redacted key", "the log shows " + S + "-or-v1-[REDACTED] and " + S + "-ant-[REDACTED]"),
    ("short prefix only", "my keys start with " + S + "-or-v1- and that's fine"),
    ("normal Spanish prompt", "¿Puedes revisar por qué el hotspot falla en 5 s? Gracias, y haz los tests en español."),
    ("kebab word ending in sk-", "run the task-" + "a" * 40),
    ("public key block", "-----BEGIN PUBLIC KEY-----\nMIIB"),
    ("empty prompt", ""),
]
for name, prompt in cases_allow:
    check("allows " + name, prompt, False)

check("allows on bad JSON (fails open, no traceback)", None, False, raw="{not json")
check("allows on empty stdin", None, False, raw="")
check("allows when prompt is not a string", None, False, raw=json.dumps({"prompt": 42}))

print("\n%d failure(s)" % failures)
sys.exit(1 if failures else 0)
