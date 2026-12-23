"""Code must come back byte-for-byte (checklist C1, found 2026-12-19).

Before this fix, a question plus a pasted Python file went to the question route, which dropped
"sentences" of code by word overlap: the output stopped parsing and the buggy function vanished.
"""
import ast
import json

import pytest

from app import code, services

PY = '''import os

PRICE_ENV = {"stripe": {"pro": "STRIPE_PRICE_PRO"}}


def price_id(provider_name, plan):
    return os.getenv(PRICE_ENV.get(provider_name, {}).get(plan, ""), "") or None


def plans():
    """Plans and their labels."""
    # labels can change without code
    return {"free": {"name": "Free"}, "pro": {"name": "Pro", "label": os.getenv("PRO_LABEL", "$9")}}


def checkout_url(user_id, plan, currency):
    name = provider_for(currency)
    price = price_id(name, plan)
    if not price:
        raise ValueError("plan not offered")
    return f"https://pay.example/{price}?u={user_id}"


def provider_for(currency):
    if currency == "inr":
        return None
    return "stripe"
'''

JS = '''import { useState } from "react";

export default function Compress({ text }) {
  const [busy, setBusy] = useState(false);
  async function run() {
    setBusy(true);
    const res = await fetch("/api/compress", { method: "POST", body: JSON.stringify({ text }) });
    setBusy(false);
    return res.json();
  }
  return (
    <button onClick={run} disabled={busy}>
      Compress
    </button>
  );
}
'''

TRACE = '''Traceback (most recent call last):
  File "/app/routes.py", line 201, in checkout
    return {"url": billing.checkout_url(user["sub"], req.plan, req.currency)}
  File "/app/billing.py", line 18, in checkout_url
    price = price_id(name, plan)
  File "/app/billing.py", line 7, in price_id
    return os.getenv(PRICE_ENV.get(provider_name, {}).get(plan, ""), "") or None
AttributeError: 'NoneType' object has no attribute 'get'
'''

DIFF = '''diff --git a/app/billing.py b/app/billing.py
index 1a2b3c4..5d6e7f8 100644
--- a/app/billing.py
+++ b/app/billing.py
@@ -5,6 +5,6 @@ PRICE_ENV = {"stripe": {"pro": "STRIPE_PRICE_PRO"}}

 def price_id(provider_name, plan):
-    return os.getenv(PRICE_ENV.get(provider_name, {}).get(plan, ""), "") or None
+    return os.getenv(PRICE_ENV.get(provider_name or "", {}).get(plan, ""), "") or None


 def plans():
'''

# The blank and `def plans():` context lines that are not next to the change are gone.
TRIMMED_DIFF = DIFF.replace('@@ -5,6 +5,6 @@ PRICE_ENV = {"stripe": {"pro": "STRIPE_PRICE_PRO"}}\n\n',
                            '@@ -6,3 +6,3 @@ PRICE_ENV = {"stripe": {"pro": "STRIPE_PRICE_PRO"}}\n').replace(
    "\n\n\n def plans():\n", "\n\n")

PKG = json.dumps({"name": "app", "scripts": {"dev": "vite", "build": "vite build"},
                  "dependencies": {"react": "^19.0.0"}}, indent=2)


def auto(text, level="medium"):
    return services.compress_prompt(text, method="auto", level=level, tokenizer_ids=["gpt-4o"])


def fenced(lang, body):
    return f"```{lang}\n{body}```"


CASES = {
    "python": ("Hi, can you please help me? Why does checkout crash when currency is inr? Thanks so much!\n"
               + fenced("python", PY), PY),
    "jsx": ("Can you add a loading spinner to the compress button in this component?\n" + fenced("jsx", JS), JS),
    "trace": ("I get this error, what is wrong with my billing code?\n" + fenced("", TRACE)
              + "\nHere is the file:\n" + fenced("python", PY), PY),
    "diff": ("Please review this diff for bugs, thank you!\n" + fenced("diff", DIFF), DIFF),
    "json": ("Why does npm install fail with this package.json?\n" + fenced("json", PKG), PKG),
}


@pytest.mark.parametrize("name", sorted(CASES))
@pytest.mark.parametrize("level", ["light", "medium", "aggressive"])
def test_fenced_code_comes_back_unchanged(name, level):
    prompt, body = CASES[name]
    result = auto(prompt, level)
    # The two stated exceptions: diffs lose context lines above light, and aggressive shortens
    # functions the traceback does not name (tests/test_code_savings.py).
    if name == "diff" and level != "light":
        body = TRIMMED_DIFF
    if name == "trace" and level == "aggressive":
        assert result["auto"]["code_shrunk"]["functions"] == ["plans"]
        body = body[body.index("def checkout_url"):]
    assert body in result["compressed"], f"{name}: code was edited"
    assert result["auto"]["route"] == "code"
    assert result["auto"]["code_locked"]["intact"] == result["auto"]["code_locked"]["total"]


def test_python_still_parses_and_keeps_the_buggy_function():
    result = auto(CASES["python"][0], "aggressive")
    body = result["compressed"].split("```python\n", 1)[1].split("```", 1)[0]
    ast.parse(body)
    assert "def price_id(provider_name, plan):" in body
    assert 'return os.getenv(PRICE_ENV.get(provider_name, {}).get(plan, ""), "") or None' in body


@pytest.mark.parametrize("body", [PY, JS, TRACE, DIFF])
def test_unfenced_code_is_detected_and_kept(body):
    prompt = "Why does this break when the currency is inr?\n\n" + body
    result = auto(prompt, "light" if body is DIFF else "medium")
    assert body.strip() in result["compressed"]
    assert result["auto"]["route"] == "code"


def test_code_route_is_honest_about_small_savings():
    result = auto(CASES["jsx"][0])
    assert result["note"]["code"] == "already_lean"


def test_prose_around_code_is_still_cleaned():
    result = auto("Hi there! I would really appreciate it if you could explain this function.\n"
                  + fenced("python", PY))
    assert "I would really appreciate it if you could" not in result["compressed"]
    assert PY in result["compressed"]


def test_small_snippet_in_a_long_document_is_locked_on_the_question_route():
    doc = " ".join(f"Section {i} describes the billing system and how plans renew each month for team accounts."
                   for i in range(40))
    snippet = fenced("python", "def renew(plan):\n    return plan.period_end + timedelta(days=30)\n")
    text = f"{doc}\n{snippet}\n{doc}\n\nWhat does renew return for a team plan?"
    result = auto(text, "aggressive")
    assert result["auto"]["route"] != "code"  # mostly prose, so the normal route runs
    assert snippet in result["compressed"]
    assert result["auto"]["code_locked"]["intact"] == result["auto"]["code_locked"]["total"]


def test_explicit_rules_method_warns_when_it_edits_code():
    text = "Explain why this fails.\nresult = compute(values)  # sum   all values\nreturn result\n"
    result = services.compress_prompt(text, method="rules", tokenizer_ids=["gpt-4o"])
    assert result["compressed"] != text
    assert "code_changed" in [w["code"] for w in result["warnings"]]


def test_explicit_method_that_leaves_code_alone_does_not_warn():
    text = "Hi! Could you please explain this?\n```python\nx = 1\nprint(x)\n```"
    result = services.compress_prompt(text, method="rules", protected_spans=[
        {"start": text.index("```"), "end": len(text)}], tokenizer_ids=["gpt-4o"])
    assert "code_changed" not in [w["code"] for w in result["warnings"]]


@pytest.mark.parametrize("prose", [
    "Hi! Could you please help me write an email to my landlord? The heating has been broken since Monday.",
    "If you could keep it polite, that would be great. Return the draft as plain text.",
    "Let me know if you need anything else. Thanks so much in advance!",
    "Summarize the following article in three bullet points for a busy manager.",
    "For each item, list the price and the date. Then explain which one is cheapest.",
    "What is the capital of France? Answer in one word.",
])
def test_ordinary_prose_is_not_mistaken_for_code(prose):
    text = "\n".join([prose] * 3)
    assert code.find_code_spans(text) == []


def test_inline_code_is_locked():
    spans = code.find_code_spans("Rename `user_id` to `account_id` everywhere, please.")
    assert len(spans) == 2


def test_unclosed_fence_runs_to_the_end():
    text = "Fix this:\n```python\ndef f(:\n    pass\n"
    spans = code.find_code_spans(text)
    assert spans and spans[-1]["end"] == len(text)


def test_triple_quotes_around_a_document_are_not_code():
    doc = "\n".join(["The heating system was installed in 2019 and serviced every year since."] * 6)
    text = f'Summarize the text below in two sentences.\n"""\n{doc}\n"""'
    assert code.find_code_spans(text) == []
    assert auto(text)["auto"]["route"] != "code"


def test_docstrings_next_to_code_are_locked():
    body = 'def f(x):\n    """Return x.\n\n    Longer words here.\n    """\n    return x\n'
    text = "Explain this:\n" + body
    assert body.strip() in auto(text)["compressed"]


@pytest.mark.parametrize("text", [
    "Roles:\n Graziano - W. Shakespeare, Satisfaction (\"The Venetian Merchant\");\n Armand - J. Anouilh, \"Colombe\";\n"
    " Prince - L. Razumovskaya \"The Little Mermaid\";",
    "Selo, Kargopolsky District, a village in Khotenovsky Selsoviet;\nSelo, Nyandomsky District, a village in Limsky "
    "Selsoviet;\nSelo, Verkhnetoyemsky District, a village;",
    "Chapter one ends here.\n\n~~~\n\nNext morning was Sunday. Layton got up and walked into the kitchen.\n\n~~~\n\nThe end.",
    "Shopping list:\n* eggs\n* milk\n* bread",
])
def test_prose_lists_and_separators_are_not_code(text):
    assert code.find_code_spans(text) == []


def test_closing_fence_with_text_after_it_ends_the_block():
    text = "Format the answer as:\n```JSON\n{\n...\n}\n``` I really appreciate your help with this."
    spans = code.find_code_spans(text)
    assert len(spans) == 1 and "appreciate" not in text[spans[0]["start"]:spans[0]["end"]]
