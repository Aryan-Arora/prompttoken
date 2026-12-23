"""Compression candidates for ordinary prompts: no separate question, not math.

Written BEFORE the test set (IFEval) was downloaded, so the patterns are not fitted to it.

Pass mark, also written before any run (app/prose_eval.py applies it):
  A method is SAFE if, on the held-out half, it keeps at least 95% of the instruction-following
  score of the uncompressed prompts, with the paired 95% interval's lower end at 90% or more.
  It is WORTH USING if it also saves at least 5% of tokens.
  The prose route of `auto` gets the worth-using method with the largest saving. If none passes,
  the route should fall back to cleanup only, because today's word pruning would then be unproven
  or harmful.
  Also reported, not part of the pass: how similar each answer stays to the uncompressed answer,
  since following the format while losing the topic would otherwise look fine.

Follow-up, written 2026-12-11 BEFORE running it (app/prose_auto_check.py --variant clean_first):
  Word pruning alone can drop the middle of a request phrase ("I want you to focus" became "I want
  to focus"), changing who does what. Candidate: strip filler first (strip_filler, rule sentences
  protected), then the same LLMLingua-2 light pruning with rule sentences locked. The thank-you
  pattern also accepts "so much in advance" (it accepted only one of the two words before).
  It replaces the shipped `auto` prose route only if, on the same held-out half (n=271), it passes
  the pass mark above, saves at least 15% of tokens, and follows instructions no worse than the
  shipped route by more than 1 point (49.06% today). Otherwise the shipped route stays.
"""
import re

from . import compressor, improved, lm_pruner

LL2_MODEL = "microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank"

# Sentences that tell the answerer what the reply must look like.
_FORMAT = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:\w+\s+)?"
    r"(?:words?|sentences?|paragraphs?|bullets?|points?|sections?|lines?|times?|items?|options?)\b"
    r"|\b(?:at least|at most|no more than|less than|fewer than|more than|exactly|under|maximum|minimum)\b"
    r"|\b(?:respond|reply|answer|response|output|format|title|heading|json|markdown|table|bullet|"
    r"capital|uppercase|lowercase|comma|quotation|quotes|highlight|placeholder|brackets?|postscript|"
    r"p\.s|signature|tone|language)\b"
    r"|\b(?:include|mention|use|contain|start|begin|end|finish|wrap|separate|repeat|avoid)\b[^.!?\n]*"
    r"\b(?:word|phrase|letter|with|the|your|it)\b"
    r"|[\"“][^\"”]{1,80}[\"”]",
    re.I,
)

_FILLER = [
    r"\bI was wondering if you (?:could|would|can) (?:please |possibly )?",
    r"\b(?:could|would|can|will) you (?:please |kindly )?(?:be able to )?",
    r"\bI(?:'d| would) (?:really )?(?:like|love|appreciate it if) (?:for )?you (?:to|could) ",
    r"\bI (?:want|need) you to ",
    r"\b(?:please |kindly )",
    r"\bif (?:you don'?t mind|possible),? ",
    r"\bthank(?:s| you)(?: so much| very much)?(?: in advance)?[.!]?(?=\s*$)",
    r"\b(?:basically|actually|really|very|just|simply|kind of|sort of|in order)\s+(?=to\b|\w)",
    r"\b(?:hi|hello|hey)(?: there)?[,!.]\s+",
    r"\bI hope (?:you(?:'re| are) (?:doing )?well|this (?:message )?finds you well)[.!]?\s*",
]
_FILLER_RE = re.compile("|".join(_FILLER), re.I)


def instruction_spans(text):
    """Directive sentences (improved.rule_spans) plus sentences that constrain the reply."""
    spans = improved.rule_spans(text)
    for m in re.finditer(r"[^.!?\n]+[.!?]*", text):
        piece = m.group()
        if piece.strip() and _FORMAT.search(piece):
            lead = len(piece) - len(piece.lstrip())
            spans.append({"start": m.start() + lead, "end": m.start() + len(piece.rstrip())})
    return spans


def _quoted_spans(text):
    return [{"start": m.start(), "end": m.end()} for m in re.finditer(r"[\"“`][^\"”`\n]{1,200}[\"”`]", text)]


def strip_filler(text, protected_spans=()):
    """Remove politeness and padding phrases, never inside quotes or caller-protected spans."""
    locked = [(s["start"], s["end"]) for s in list(protected_spans) + _quoted_spans(text)]
    out, last = [], 0
    for m in _FILLER_RE.finditer(text):
        if lm_pruner._overlaps(m.start(), m.end(), locked):
            continue
        out.append(text[last:m.start()])
        last = m.end()
    out.append(text[last:])
    result = "".join(out)
    result = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), result)
    return compressor.compress(result)["compressed"] if not protected_spans else result


def ll2_scorer(text, device=None):
    """(start, end, keep-probability) per sub-token from Microsoft's LLMLingua-2 compressor model.
    Used with the same word budget and locks as our other pruners; this is not their package."""
    import torch

    from . import ranker

    device = ranker._device(device)
    tok, model = _load_ll2(device)
    enc = tok(text, return_offsets_mapping=True, add_special_tokens=False)
    ids, offsets = enc["input_ids"], enc["offset_mapping"]
    out = []
    for lo in range(0, len(ids), 510):
        window = [tok.cls_token_id, *ids[lo:lo + 510], tok.sep_token_id]
        with torch.no_grad():
            logits = model(torch.tensor([window], device=device)).logits[0, 1:-1]
        probs = torch.softmax(logits.float(), dim=-1)[:, 1].tolist()
        out += [(a, b, p) for (a, b), p in zip(offsets[lo:lo + 510], probs)]
    return out


_LL2_CACHE = {}


def _load_ll2(device):
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    if device not in _LL2_CACHE:
        model = AutoModelForTokenClassification.from_pretrained(LL2_MODEL, use_safetensors=True)
        _LL2_CACHE[device] = (AutoTokenizer.from_pretrained(LL2_MODEL), model.to(device).eval())
    return _LL2_CACHE[device]


def clean_then_prune(text, scorer):
    """Filler removed first, then light pruning with rule sentences locked (see the follow-up above)."""
    cleaned = strip_filler(text, protected_spans=improved.rule_spans(text))
    return lm_pruner.prune(cleaned, "light", improved.rule_spans(cleaned), keep_risky=True, scorer=scorer)["compressed"]


def prune_locked(text, level, scorer, protected_spans=()):
    """Word pruning with risky words AND instruction sentences locked."""
    spans = list(protected_spans) + instruction_spans(text) + _quoted_spans(text)
    return lm_pruner.prune(text, level, spans, keep_risky=True, scorer=scorer)["compressed"]


REWRITE_SYSTEM = (
    "You shorten prompts. Rewrite the user's text in fewer words. Keep every instruction, number, name, "
    "quoted phrase and negation. Do not answer it. Reply with the rewritten text only."
)
_MUST_SURVIVE = re.compile(r"\d+(?:[.,]\d+)*|[\"“][^\"”\n]{1,200}[\"”]|\b[A-Z][\w-]*[A-Z0-9]\w*\b|(?<![.!?]\s)(?<!^)\b[A-Z][a-z]+\b")
_NEGATION = re.compile(r"\b(?:no|not|never|none|without|nor|neither|cannot|\w+n't)\b", re.I)


def rewrite_is_safe(original, rewritten):
    """Accept a model rewrite only if it is shorter and lost no number, quote, name or negation."""
    if not rewritten.strip() or len(rewritten) >= len(original):
        return False
    low = rewritten.lower()
    if any(m.group().lower() not in low for m in _MUST_SURVIVE.finditer(original)):
        return False
    return len(_NEGATION.findall(rewritten)) >= len(_NEGATION.findall(original))
