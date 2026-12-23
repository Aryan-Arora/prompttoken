"""Task router: pick a compression method that the benchmarks say is safe for this kind of prompt.

Evidence behind the rules (all in backend/results/, summarised in context.md):

* A separate question exists (RAG, QA, long context): query-aware sentence selection was the best
  method on SQuAD and BoolQ at every level, so use it. No word-level method beat it.
* No question and the text looks like a math or quantity-reasoning problem: GSM8K showed word-level
  pruning destroys accuracy (29% retained at about 36% saved, even with numbers locked) while the
  rule-based cleanup stayed within noise, so use rules only.
* Anything else without a question: risky-word-safe pruning (`lm_safe`) was the best word-level
  method on SQuAD, but this case has the least evidence, so the reason string says so.

`looks_like_math` is a heuristic, not understanding. `python -m app.router` measures how often it
fires on each dataset; its thresholds were chosen on the GSM8K and SQuAD training splits and the
numbers it prints are from the evaluation splits.
"""
import re

_NUMBER = re.compile(r"(?<![A-Za-z])\d[\d,]*(?:\.\d+)?")
_NUMBER_WORD = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|forty|fifty|"
    r"hundred|thousand|dozen|half|twice|double|triple|third|quarter)\b", re.I)
_ASKS = re.compile(r"\bhow (many|much|long|far|old|tall|fast|often)\b|\bwhat (is|was|are) the (total|sum|average|"
                   r"difference|number|cost|price)\b|\bin total\b|\baltogether\b", re.I)
_QUANTITY = re.compile(
    r"\b(each|every|per|times|percent|%|more than|less than|fewer than|left|remain\w*|total|"
    r"spent|spends|earns?|earned|pays?|paid|buys?|bought|sells?|sold|costs?|saves?|saved|"
    r"gives?|gave|splits?|shares?|shared|hours?|minutes?|dollars?|\$)\b|[$%]", re.I)

MATH_SCORE_THRESHOLD = 4  # chosen on the training splits: 91.9% of GSM8K train flagged, 0.5% of SQuAD train passages


def math_score(text):
    """Count of independent signals that the text is a quantity-reasoning problem."""
    numbers = len(_NUMBER.findall(text)) + len(_NUMBER_WORD.findall(text))
    score = 0
    score += 1 if numbers >= 2 else 0
    score += 1 if numbers >= 4 else 0
    score += 2 if _ASKS.search(text) else 0
    score += 1 if len(_QUANTITY.findall(text)) >= 2 else 0
    score += 1 if text.rstrip().endswith("?") else 0
    return score


def looks_like_math(text):
    return math_score(text) >= MATH_SCORE_THRESHOLD


def choose(text, query="", level="medium", detector=None):
    """Return {"method", "level", "reason"} for the shared compress service."""
    if query and query.strip():
        return {
            "method": "query", "level": level,
            "reason": "A question is available: query-aware sentence selection was the best method "
                      "on SQuAD and BoolQ at every level.",
        }
    if (detector or looks_like_math)(text):
        return {
            "method": "rules", "level": level,
            "reason": "The text looks like a quantity-reasoning problem. Word-level pruning cut GSM8K "
                      "accuracy sharply even with numbers locked, so only rule cleanup is applied.",
        }
    return {
        "method": "lm", "level": level, "keep_risky": True,
        "reason": "No question and no math signals: risky-word-safe pruning was the best word-level "
                  "method on SQuAD. Least evidence of the three routes; check the result.",
    }


def _detection_report(samples, n_label):
    flagged = sum(looks_like_math(t) for t in samples)
    return f"{n_label:<34}{flagged:>6} / {len(samples):<6}{100 * flagged / len(samples):>7.1f}% flagged"


if __name__ == "__main__":
    from datasets import load_dataset

    gsm_test = [e["question"] for e in load_dataset("openai/gsm8k", "main", split="test")]
    squad_val = list({e["context"] for e in load_dataset("rajpurkar/squad", split="validation")})
    boolq_val = [e["passage"] for e in load_dataset("google/boolq", split="validation")]
    hotpot = load_dataset("hotpotqa/hotpot_qa", "distractor", split="validation")
    hotpot_ctx = [" ".join("".join(s) for s in e["context"]["sentences"]) for e in hotpot.select(range(1000))]
    print(f"threshold {MATH_SCORE_THRESHOLD}; share of texts the detector calls math (no question given)")
    print(_detection_report(gsm_test, "GSM8K test problems (should be high)"))
    print(_detection_report(squad_val, "SQuAD validation passages"))
    print(_detection_report(boolq_val, "BoolQ validation passages"))
    print(_detection_report(hotpot_ctx, "HotpotQA validation contexts"))


# ---- router2: a broader math detector (candidate; the original above is unchanged) ----
_ASKS_MORE = re.compile(
    r"\bwhat (?:percent\w*|fraction|distance|amount|would|will|is|was|are)\b|\bcalculate\b|\bdetermine\b|"
    r"\bfind (?:the|how|out)\b|\bwhat's\b", re.I)
_UNITS = re.compile(
    r"\b(?:inch\w*|feet|foot|miles?|kilomet\w+|met(?:er|re)s?|pounds?|kilograms?|ounces?|cups?|gallons?|"
    r"liters?|years?|months?|weeks?|days?|twice as|times as|age)\b", re.I)


def looks_like_math_v2(text):
    """The original detector, or: at least two numbers plus an explicit request for a computed value.

    A request is a "how many/much" style question, a "what is/percentage..." or "calculate/find"
    phrasing together with a question mark or an imperative, so that plain prose containing numbers
    is not flagged.
    """
    if looks_like_math(text):
        return True
    numbers = len(_NUMBER.findall(text)) + len(_NUMBER_WORD.findall(text))
    if numbers < 2:
        return False
    asked = bool(_ASKS.search(text) or _ASKS_MORE.search(text))
    posed = "?" in text or bool(re.search(r"\b(?:calculate|determine|find)\b", text, re.I))
    return asked and posed
