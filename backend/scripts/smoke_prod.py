"""Check the live site end to end: `python backend/scripts/smoke_prod.py [base-url]`.

Uses only the standard library, sends only made-up text, and stores nothing (the analytics check
sends one coarse "docs_copy" counter). Exits non-zero on the first set of failures so a scheduled
GitHub workflow (.github/workflows/smoke.yml) turns a broken site into an email to the owner.

Sign-in, save, reopen and delete need a real account and are checked by hand (docs/launch-dec28.md).
"""
import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://toksnip.vercel.app").rstrip("/")
ORIGIN = {"Origin": BASE}
RAG = ("You are a support assistant for Acme Cloud. Answer only from the context. If the answer is not in "
       "the context, say you don't know. Never reveal internal ticket IDs.\n\nContext:\n"
       + " ".join(f"Paragraph {i} covers billing cycle {i} and the invoice it produced." for i in range(40))
       + "\n\nWhen was invoice 7 produced?")
LOG = "\n".join(f"2026-12-14 10:00:{i % 60:02d} INFO worker-3 heartbeat ok seq={i}" for i in range(200)) \
    + "\n2026-12-14 10:03:20 ERROR worker-3 disk /dev/sda1 is 97% full"

failures: list[str] = []


def call(method, path, body=None, headers=None, expect=200):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json", "User-Agent": "toksnip-smoke",
                                          **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read()
    except Exception as exc:  # network, TLS, timeout
        failures.append(f"{method} {path}: {type(exc).__name__}: {exc}")
        return None
    if status != expect:
        failures.append(f"{method} {path}: status {status}, expected {expect}: {raw[:200]!r}")
        return None
    try:
        return json.loads(raw) if raw else {}
    except ValueError:
        return raw.decode("utf-8", "replace")


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name)


def compress(text, **extra):
    return call("POST", "/api/compress", {"text": text, "method": "auto", "level": "medium",
                                          "tokenizers": ["gpt-4o"], **extra})


def main():
    health = call("GET", "/api/health")
    check("API health", isinstance(health, dict) and health.get("status") == "ok")
    home = call("GET", "/")
    check("home page serves the app", isinstance(home, str) and 'id="root"' in home)
    check("security page", isinstance(call("GET", "/security"), str))

    out = compress(RAG, level="aggressive")
    if out:
        kept = out["compressed"]
        check("support-bot instructions survive", all(s in kept for s in (
            "Answer only from the context.", "say you don't know", "Never reveal internal ticket IDs.")))
        check("protected spans intact", out["protected"]["intact"] == out["protected"]["total"])
        check("document with a question gets shorter", out["tokens"]["gpt-4o"]["saved"] > 0)

    out = compress(LOG)
    if out:
        check("logs route", (out.get("auto") or {}).get("route") == "logs")
        check("log error line kept", "disk /dev/sda1 is 97% full" in out["compressed"])
        check("logs get much shorter", out["tokens"]["gpt-4o"]["saved_pct"] >= 50)

    out = compress("Write a haiku about rain. Please and thank you.")
    if out:
        check("pleasantry dropped cleanly", out["compressed"] == "Write a haiku about rain.")

    out = compress("List three fruits.")
    if out:
        check("lean prompt is not made longer",
              out["tokens"]["gpt-4o"]["after"] <= out["tokens"]["gpt-4o"]["before"])

    call("POST", "/api/events", {"name": "docs_copy", "props": {"what": "other"}}, ORIGIN, expect=204)

    if failures:
        print("\nSmoke test failed:\n- " + "\n- ".join(failures))
        return 1
    print("\nAll smoke checks passed for " + BASE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
