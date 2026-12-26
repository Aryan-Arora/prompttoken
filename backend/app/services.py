"""Framework-independent Toksnip application services.

FastAPI and MCP both call this module so prompt processing cannot drift between
transports. These functions do not send prompt text to a model API or another
service. Optional local model methods may download model weights on first use.
"""

import os
import re
import time
from typing import Literal

from . import (code, code_shrink, compressor, improved, language, lint, lm_pruner, logs, prose, question_detect, ranker, remote_ml, risk,
               router, tokenizers, writing)

MAX_TEXT_CHARACTERS = 300_000  # the website accepts 200,000; this leaves room for API callers
ENGLISH_TESTED = {"en"}  # languages word pruning has passed its tests on
LANGUAGE_NAMES = {"es": "Spanish", "fr": "French", "de": "German", "pt": "Portuguese", "it": "Italian",
                  "hi": "Hindi", "hi-Latn": "Hindi in Latin letters (Hinglish)", "zh": "Chinese",
                  "ja": "Japanese", "ko": "Korean", "ar": "Arabic", "ru": "Russian", "ur": "Urdu",
                  "bn": "Bengali", "pa": "Punjabi", "gu": "Gujarati", "or": "Odia", "ta": "Tamil",
                  "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "el": "Greek"}

CompressionMethod = Literal["rules", "lm", "query", "question_lm", "hybrid", "auto", "logs"]
CompressionLevel = Literal["light", "medium", "aggressive"]


class ServiceInputError(ValueError):
    """The caller supplied an invalid Toksnip operation."""


class ServiceDependencyError(RuntimeError):
    """An optional local dependency required by an operation is unavailable."""


def tokenizer_catalog() -> dict:
    return {
        "tokenizers": list(tokenizers.SUPPORTED.keys()),
        "details": {
            tokenizer_id: {"label": spec["label"]}
            for tokenizer_id, spec in tokenizers.SUPPORTED.items()
        },
    }


def tokenize_prompt(text: str, tokenizer_ids: list[str]) -> dict:
    if not text:
        raise ServiceInputError("text must not be empty")
    if not tokenizer_ids:
        raise ServiceInputError("tokenizers must not be empty")

    results, unavailable = {}, {}
    for tokenizer_id in tokenizer_ids:
        try:
            results[tokenizer_id] = tokenizers.tokenize(text, tokenizer_id)
        except tokenizers.TokenizerUnavailable as exc:
            unavailable[tokenizer_id] = str(exc)
        except ValueError as exc:
            raise ServiceInputError(str(exc)) from exc
    if not results:
        raise ServiceDependencyError(next(iter(unavailable.values())))
    # Offline, a tokenizer whose vocabulary was never downloaded cannot count; the others still can,
    # so answer with what works and say which were left out.
    return {"results": results, "unavailable": unavailable} if unavailable else {"results": results}


def analyze_prompt(text: str, tokenizer_ids: list[str]) -> dict:
    """Return tokenization and lint evidence without changing or storing text."""
    tokenized = tokenize_prompt(text, tokenizer_ids)
    return {
        **tokenized,
        "lint": lint.lint(text),
        "processing": {
            "local": True,
            "stored": False,
            "forwarded": False,
        },
    }


def lint_prompt(text: str) -> dict:
    return lint.lint(text)


_EQUATION = re.compile(r"\d\s*[-+*/^=×÷]\s*[\w(]|[\w)]\s*=\s*[\w(-]|\\(?:frac|sqrt|sum|int)\b")
_SOLVE = re.compile(r"\b(?:solve|simplify|evaluate|compute|calculate|factori[sz]e|differentiate|integrate|"
                    r"derivative|integral|equation|expand|prove)\b", re.I)


def looks_like_math_expression(text: str) -> bool:
    """A short text with equations and a request to work them out ("Solve 3x + 7 = 31").

    router.looks_like_math_v2 targets word problems; this covers bare equations. It only applies to
    short texts, because a long document can contain a formula without being a maths problem.
    """
    if len(text) > 1500:
        return False
    return len(_EQUATION.findall(text)) >= 2 and bool(_SOLVE.search(text))


def _unchanged(text: str, spans: list[dict]) -> dict:
    """A preview that leaves the whole text as it is."""
    return {"compressed": text, "segments": [{"kind": "kept", "text": text}], "removed": [],
            "protected": {"total": 1, "intact": 1}}


def _auto_compress(text: str, spans: list[dict], level: str, query: str) -> dict:
    """Route to the method the benchmarks support for this prompt, with rule sentences protected.

    The route comes from router.choose with the broader math detector; sentences phrased as
    directives are locked automatically. The reported `protected` counts cover only the caller's own
    spans; automatically locked rules are reported separately under `auto`.
    """
    is_log = logs.looks_like_log(text)
    if is_log or logs.looks_like_tool_output(text):
        # Test runs and build output lack timestamps, so they used to miss the log check and land on
        # the code route, which keeps them whole (0.1% saved on a pytest run, 2026-12-19).
        found = None if query.strip() else question_detect.find_log_question(text, logs.is_log_line)
        # The question is never folded away. It does not steer what is kept: the log rules do that.
        locked = list(spans) + ([{"start": found["start"], "end": found["end"]}] if found else [])
        edits = code_shrink.plan(text, level, [], avoid=_span_pairs(locked))
        if edits:
            shrunk = code_shrink.apply(text, edits)
            moved = [dict(zip(("start", "end"), code_shrink.map_span(s["start"], s["end"], edits))) for s in locked]
            result = _rebase(text, logs.preview(shrunk, level, moved), edits, spans, lines=True)
        else:
            result = logs.preview(text, level, locked)
        result["protected"] = compressor.protected_stats(
            text, compressor._merge_spans(_span_pairs(spans), len(text)), result["compressed"])
        reason = ("This looks like a log: repeated lines were collapsed; every distinct warning and error "
                  "message is kept." if is_log else
                  "This looks like test or build output: passing tests and repeated lines were collapsed; "
                  "every failure, warning and error is kept.")
        result["auto"] = {"route": "logs", "rules_locked": {"total": 0, "intact": 0}, "strength_applied": True,
                          "reason": reason, "code_shrunk": code_shrink.summary(edits)}
        if found:
            result["auto"]["question"] = {"detected": True, "text": found["text"]}
        return result
    rules = improved.instruction_spans(text)
    code_spans = code.find_code_spans(text)
    if code_spans:
        # If everything from the first code line to the end of the text, or to the last code line,
        # parses as one file, it is one file and the detector only missed lines of it. Without this a
        # file of long "exports.a = exports.b = ..." lines was taken for an article and lost statements.
        start = code_spans[0]["start"]
        for end in (len(text.rstrip()), code_spans[-1]["end"]):
            if (len(code_spans) > 1 or end > code_spans[-1]["end"]) and code_shrink.is_source(text[start:end]):
                code_spans = [{**code_spans[0], "end": end}]
                break
    locked = list(spans) + rules + code_spans
    found = None
    if code_spans and code.code_share(text, code_spans) >= CODE_ROUTE_SHARE:
        # Mostly code: sentence ranking and word pruning delete statements and break syntax, so code
        # is kept exactly and only the prose around it gets rule cleanup.
        found = question_detect.find_question(text) if not query.strip() else None
        if found:
            locked.append({"start": found["start"], "end": found["end"]})
        # app/code_shrink.py minifies JSON, folds library stack frames, trims diff context and, at
        # aggressive, shortens functions the prompt does not mention; everything else in the code is
        # kept exactly. Edits never touch the caller's spans or locked instructions.
        if code.code_share(text, code_spans) >= ALL_CODE_SHARE:
            # Nearly all code (a pasted file): lines the detector missed sit between code lines and
            # are code too, so lock from the first code line to the last. Prose before and after is
            # still cleaned; JSON and stack-frame edits still apply.
            locked.append({"start": code_spans[0]["start"], "end": code_spans[-1]["end"]})
        avoid = _span_pairs(list(spans) + rules + ([found] if found else []))
        edits = code_shrink.plan(text, level, code_spans, avoid=avoid, hint=query)
        shrunk = code_shrink.apply(text, edits)
        moved = [dict(zip(("start", "end"), code_shrink.map_span(s["start"], s["end"], edits))) for s in locked]
        result = _rebase(text, compressor.compress(shrunk, moved), edits, spans) if edits else \
            compressor.compress(text, locked)
        untouched = [c for c in code_spans if not any(c["start"] < e and s < c["end"] for s, e, _, _ in edits)]
        merged = compressor._merge_spans([(c["start"], c["end"]) for c in untouched], len(text))
        result["protected"] = compressor.protected_stats(
            text, compressor._merge_spans([(i["start"], i["end"]) for i in spans], len(text)), result["compressed"])
        shrunk_info = code_shrink.summary(edits)
        result["auto"] = {
            "route": "code", "strength_applied": any(e[3] != "json" for e in edits),
            "language": language.detect(text),
            "rules_locked": compressor.protected_stats(
                text, compressor._merge_spans([(i["start"], i["end"]) for i in rules], len(text)),
                result["compressed"]),
            "code_locked": compressor.protected_stats(text, merged, result["compressed"]),
            "code_shrunk": shrunk_info,
            "reason": "This is mostly code. Code is kept exactly as written (cutting it breaks it)"
                      + (", except " + " and ".join(
                          (["JSON spacing was removed"] if shrunk_info["json_blocks"] else [])
                          + (["library stack frames were folded"] if shrunk_info["frames_omitted"] else [])
                          + (["unchanged lines around each diff change were trimmed"]
                             if shrunk_info["diff_lines_omitted"] else [])
                          + (["functions you did not mention were cut to their signature"]
                             if shrunk_info["functions_shortened"] else []))
                         if edits else "")
                      + ". The text around it was cleaned up.",
        }
        if found:
            result["auto"]["question"] = {"detected": True, "text": found["text"]}
        return result
    # Instructions plus a "Context:" block is a support-bot or RAG prompt, whatever numbers its
    # context holds (prices tripped the maths detector in testing).
    math = (router.looks_like_math_v2(text) or looks_like_math_expression(text)) and not improved.has_material_block(text)
    if not query.strip() and (len(text) >= 1500 or not math):
        found = question_detect.find_question(text)
        if found:
            query = found["text"]
            locked.append({"start": found["start"], "end": found["end"]})
    if not query.strip() and math:
        # Maths: rule cleanup saved about 1% and word pruning broke answers (GSM8K), so leave it alone.
        result = _unchanged(text, spans)
        result["protected"] = compressor.protected_stats(text, [], result["compressed"])
        result["auto"] = {
            "route": "skip", "strength_applied": False, "rules_locked": {"total": 0, "intact": 0},
            "reason": "This looks like a maths problem. Compression saved almost nothing on maths in "
                      "testing and word pruning broke answers, so it was left unchanged.",
        }
        return result
    pick = router.choose(text, query, level, detector=router.looks_like_math_v2)
    route, reason = pick["method"], pick["reason"]
    lang = language.detect(text)
    if route == "lm" and lang not in ENGLISH_TESTED:
        # LLMLingua-2 pruning passed its instruction-following test on English prompts only.
        route = "rules"
        reason = (f"This prompt looks like {LANGUAGE_NAMES.get(lang, 'a language other than English')}. Word "
                  "pruning has only been tested on English, so only politeness words and repeats were removed.")
    if route == "query" and not lm_pruner.comparable(text, query):
        # Matching works on shared words, so a question in another script than the text finds nothing.
        route = "rules"
        reason = ("The question could not be matched to this text, because they are in different scripts or the "
                  "language has not been tested, so only politeness words and repeats were removed. Asking in "
                  "the language of the text can save more.")
    sentence_ranker = None
    if route == "query":
        # The meaning-based ranker passed its test only at aggressive (docs/evidence.md), so the
        # other levels, and installs without the ML packages or model, keep word matching.
        result, sentence_ranker = None, "words"
        if level == "aggressive" and not writing.main_script(text):  # the ranking model reads English
            try:
                result = ranker.select(text, query, level, locked, **ranker.PRESETS["rank_small"])
                sentence_ranker = "meaning"
            except (ImportError, OSError):
                pass
        if result is None:
            result = lm_pruner.select_sentences(text, query, level, locked)
    elif route == "lm":
        # Only LLMLingua-2 at light passed the instruction-following test (docs/evidence.md), so
        # ordinary prompts use it whatever level was asked for.
        try:
            # A hosted scorer when configured (remote_ml.py), otherwise the model on this machine.
            scorer = remote_ml.scorer if remote_ml.configured() else prose.ll2_scorer
            result = lm_pruner.prune(text, "light", locked, keep_risky=True, scorer=scorer)
            reason = ("Ordinary prompt: light word pruning with LLMLingua-2, the only method that kept "
                      "instruction following in testing. Stronger levels did not pass.")
        except remote_ml.TooLong:
            route = "rules"
            reason = (f"Word pruning here covers ordinary prompts up to {remote_ml.MAX_CHARACTERS:,} characters. This one "
                      "is longer, so only rule cleanup was applied.")
            result = compressor.compress(text, locked)
        except (ImportError, OSError):
            route = "rules"
            reason = ("The word-pruning route needs the ML model, which is not available here right now, "
                      "so only rule cleanup was applied.")
            result = compressor.compress(text, locked)
    else:
        result = compressor.compress(text, locked)

    def count(items):
        merged = compressor._merge_spans([(i["start"], i["end"]) for i in items], len(text))
        return compressor.protected_stats(text, merged, result["compressed"])

    result["protected"] = count(spans)
    result["auto"] = {"route": route, "reason": reason, "rules_locked": count(rules), "language": lang,
                      "code_locked": count(code_spans),
                      # strength only changes documents with a question; ordinary prompts always use light
                      "strength_applied": route == "query"}
    if found:
        result["auto"]["question"] = {"detected": True, "text": found["text"]}
    if sentence_ranker:
        result["auto"]["ranker"] = sentence_ranker
    return result


CODE_ROUTE_SHARE = 0.5  # at least this share of the text in code -> the code route
ALL_CODE_SHARE = 0.9    # at least this share -> the whole text is locked (real pasted files, 2026-12-19)


def _span_pairs(items):
    return [(i["start"], i["end"]) for i in items]


def _splice(text, segments, edits):
    """Segments of a result computed on the edited text, turned into segments against the original:
    each edit shows as its whole original text removed and its replacement added. None if an edit
    did not survive untouched inside a kept segment."""
    spots = []  # (start, end) of each replacement in the edited text
    for start, end, new, _ in edits:
        at = code_shrink.map_span(start, start, edits)[0]
        spots.append((at, at + len(new)))
    out, pos, k = [], 0, 0

    def add(kind, chunk):
        if chunk:
            if out and out[-1]["kind"] == kind:
                out[-1]["text"] += chunk
            else:
                out.append({"kind": kind, "text": chunk})

    for seg in segments:
        if seg["kind"] == "added":
            add("added", seg["text"])
            continue
        lo, hi, body = pos, pos + len(seg["text"]), seg["text"]
        while k < len(spots) and spots[k][0] < hi:
            s, e = spots[k]
            if seg["kind"] != "kept" or s < lo or e > hi:
                return None
            add("kept", body[:s - lo])
            start, end, new, _ = edits[k]
            out.append({"kind": "removed", "text": text[start:end], "code_shrink": True})
            if new:
                out.append({"kind": "added", "text": new, "code_shrink": True})
            body, lo = body[e - lo:], e
            k += 1
        add(seg["kind"], body)
        pos = hi
    while k < len(spots) and spots[k] == (pos, pos):  # a deletion at the very end of the text
        out.append({"kind": "removed", "text": text[edits[k][0]:edits[k][1]], "code_shrink": True})
        k += 1
    return out if k == len(spots) else None


def _rebase(text, result, edits, spans, lines=False):
    """`result` was computed on the text after code_shrink edits; redo its diff against what was
    pasted, so the preview shows each folded trace and minified JSON block as one change."""
    final = result["compressed"]
    segments = _splice(text, result["segments"], edits)
    if segments is None and lines:
        import difflib

        a, b = text.split("\n"), final.split("\n")
        segments = []
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            for kind, rows in (("kept", a[i1:i2]),) if op == "equal" else (("removed", a[i1:i2]), ("added", b[j1:j2])):
                if rows:
                    segments.append({"kind": kind, "text": "\n".join(rows) + "\n"})
        code_shrink.mark_segments(segments, edits)
    elif segments is None:
        segments = code_shrink.mark_segments(compressor._diff_segments(text, final), edits)
    removed = [s["text"].strip() for s in segments if s["kind"] == "removed" and s["text"].strip()]
    protected = compressor.protected_stats(text, compressor._merge_spans(_span_pairs(spans), len(text)), final)
    return {**result, "segments": segments, "removed": removed, "protected": protected}


LEAN_PCT = 3.0  # below this share of tokens saved, the result carries an "already lean" note


def _token_counts(text: str, compressed: str, tokenizer_ids: list[str]) -> tuple[dict, dict]:
    counts, unavailable = {}, {}
    for tokenizer_id in tokenizer_ids:
        try:
            before = tokenizers.tokenize(text, tokenizer_id)["count"]
            after = tokenizers.tokenize(compressed, tokenizer_id)["count"]
        except tokenizers.TokenizerUnavailable as exc:
            unavailable[tokenizer_id] = str(exc)
            continue
        except ValueError as exc:
            raise ServiceInputError(str(exc)) from exc
        saved = before - after
        counts[tokenizer_id] = {
            "before": before,
            "after": after,
            "saved": saved,
            "saved_pct": round(100 * saved / before, 1) if before else 0.0,
        }
    return counts, unavailable


def compress_prompt(
    text: str,
    protected_spans: list[dict] | None = None,
    tokenizer_ids: list[str] | None = None,
    method: CompressionMethod = "rules",
    level: CompressionLevel = "medium",
    keep_risky: bool = True,
    query: str = "",
    stable_prefix_chars: int = 0,
    max_characters: int = MAX_TEXT_CHARACTERS,
) -> dict:
    """Create a compression preview; never forwards or applies the result.

    `stable_prefix_chars` keeps that many leading characters byte-for-byte (a system prompt, say), so
    a provider's prompt cache, which matches on an exact prefix, still hits on the compressed text.
    """
    if not text:
        raise ServiceInputError("text must not be empty")
    if len(text) > max_characters:
        raise ServiceInputError(
            f"The text has {len(text):,} characters; the limit is {max_characters:,}. "
            "Compress a shorter part of it.")
    if not 0 <= stable_prefix_chars <= len(text):
        raise ServiceInputError("stable_prefix_chars must be between 0 and the length of the text")

    spans = list(protected_spans or [])
    if stable_prefix_chars:
        spans.append({"start": 0, "end": stable_prefix_chars})
    selected_tokenizers = ["gpt-4o", "llama"] if tokenizer_ids is None else tokenizer_ids
    start = time.perf_counter()
    try:
        if method == "auto":
            result = _auto_compress(text, spans, level, query)
        elif method == "lm":
            result = lm_pruner.prune(text, level, spans, keep_risky)
        elif method == "query":
            if not query.strip():
                raise ServiceInputError("query is required for method 'query'")
            result = lm_pruner.select_sentences(text, query, level, spans)
        elif method in ("question_lm", "hybrid"):
            if not query.strip():
                raise ServiceInputError(f"query is required for method '{method}'")
            scorer = lambda value: lm_pruner.question_token_surprisals(value, query)
            if method == "hybrid":
                result = lm_pruner.hybrid(text, query, level, spans, scorer=scorer)
            else:
                result = lm_pruner.prune(
                    text, level, spans, keep_risky=True, scorer=scorer
                )
        elif method == "logs":
            result = logs.preview(text, level, spans)
        elif method == "rules":
            result = compressor.compress(text, spans)
        else:
            raise ServiceInputError(f"unknown compression method: {method}")
    except ImportError as exc:
        raise ServiceDependencyError(
            "Model-based compression needs: pip install -r requirements-ml.txt"
        ) from exc

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    # The word-level risk scan is for prose; logs have their own guarantee (no distinct warning or
    # error message is dropped) and scanning thousands of removed values would be slow and noisy.
    is_log = method == "logs" or result.get("auto", {}).get("route") == "logs"
    prose_segments = [seg for seg in result["segments"] if not seg.get("code_shrink")]
    if is_log:
        reformatted = bool(((result.get("auto") or {}).get("code_shrunk") or {}).get("json_blocks"))
        asked = question_detect.find_log_question(text, logs.is_log_line) if "question" in (result.get("auto") or {}) else None
        # "Why did it fail?" is the person's question, not one of the log's errors.
        original = text[:asked["start"]] + text[asked["end"]:] if asked else text
        result["error_check"] = logs.error_check(original, result["compressed"], reformatted)
    result["lost"] = [] if is_log else risk.find_lost(result["compressed"], prose_segments)

    counts, unavailable = _token_counts(text, result["compressed"], selected_tokenizers)
    emptied = bool(text.strip()) and not result["compressed"].strip()
    if emptied or (result["compressed"] != text and (len(result["compressed"]) > len(text)
                                                     or any(c["saved"] < 0 for c in counts.values()))):
        # Never hand back something longer than what came in (seen once in the 2026-12-14 simulation), or
        # nothing at all: "Hello" alone is all filler, and pasting an empty result would delete it.
        route_info = result.get("auto")
        result = _unchanged(text, spans)
        result["protected"] = compressor.protected_stats(
            text, compressor._merge_spans([(s["start"], s["end"]) for s in spans], len(text)), text)
        result["lost"] = []
        if route_info is not None:
            result["auto"] = {**route_info, "route": "skip", "strength_applied": False,
                              "reason": "The whole text is filler, so it was left unchanged." if emptied else
                                        "Compressing this would not have made it shorter, so it was left "
                                        "unchanged."}
        counts, unavailable = _token_counts(text, text, selected_tokenizers)

    if unavailable and not counts:
        raise ServiceDependencyError(next(iter(unavailable.values())))
    if unavailable:
        result["unavailable_tokenizers"] = unavailable
    if result["protected"]["intact"] != result["protected"]["total"]:
        raise RuntimeError("protected-span invariant failed")

    warnings = []
    invalid = sum(1 for s in spans if s["start"] < 0 or s["end"] <= s["start"] or s["end"] > len(text))
    if invalid:
        # The v1 API has always accepted these; saying nothing would let a caller think text is locked.
        warnings.append({"code": "protected_span_out_of_range",
                         "message": f"{invalid} protected range{'s' if invalid != 1 else ''} did not fit the text "
                                    "and may protect less than you meant. Offsets count Unicode characters."})
    if method not in ("auto", "logs") and result["compressed"] != text:
        found_code = code.find_code_spans(text)
        if found_code:
            merged = compressor._merge_spans([(c["start"], c["end"]) for c in found_code], len(text))
            kept = compressor.protected_stats(text, merged, result["compressed"])
            if kept["intact"] < kept["total"]:
                changed = kept["total"] - kept["intact"]
                warnings.append({"code": "code_changed",
                                 "message": f"{changed} piece{'s' if changed != 1 else ''} of code "
                                            f"{'were' if changed != 1 else 'was'} edited, which can break it. "
                                            "Use Auto, which keeps code exactly as written, or protect the "
                                            "code before compressing."})
    shortened = ((result.get("auto") or {}).get("code_shrunk") or {}).get("functions") or []
    if shortened and result["compressed"] != text:
        names = ", ".join(shortened[:5]) + (f" and {len(shortened) - 5} more" if len(shortened) > 5 else "")
        warnings.append({"code": "functions_shortened",
                         "message": f"{len(shortened)} function{'s' if len(shortened) != 1 else ''} not named in "
                                    f"your question or traceback {'were' if len(shortened) != 1 else 'was'} cut to "
                                    f"the signature: {names}. Use Medium to keep all the code."})
    word_level = method in ("lm", "question_lm", "hybrid")
    lang = (result.get("auto") or {}).get("language") or (None if is_log else language.detect(text))
    if word_level and lang and lang not in ENGLISH_TESTED:
        warnings.append({"code": "untested_language",
                         "message": f"Word pruning has only been tested on English, and this looks like "
                                    f"{LANGUAGE_NAMES.get(lang, 'another language')}. Check the result "
                                    "carefully, or use Auto or Rule-based cleanup."})
    if level == "aggressive" and word_level:
        warnings.append({"code": "aggressive_word_pruning",
                         "message": "Aggressive word pruning can drop facts without a trace. Read the "
                                    "removed text before using the result."})
    changes = [] if is_log or result["compressed"] == text else risk.meaning_changes(
        text, result["compressed"], [seg for seg in result["segments"] if not seg.get("code_shrink")])
    result["meaning_changes"] = changes
    if changes:
        reasons = []
        if any(c["kind"] == "who_or_what_removed" for c in changes):
            reasons.append("the person asked to do something was removed")
        if any(c["kind"] == "reference_without_context" for c in changes):
            reasons.append("a kept sentence points back to one that was dropped")
        warnings.append({"code": "possible_meaning_change",
                         "message": f"The meaning may have changed in {len(changes)} "
                                    f"place{'s' if len(changes) != 1 else ''}: {' and '.join(reasons)}. "
                                    "Check below, or use a lighter level.",
                         "examples": [c["text"] for c in changes]})
    lost_for_warning = result["lost"]
    if (result.get("auto") or {}).get("route") == "query" or method == "query":
        # Sentence selection drops whole sentences that do not bear on the question, so the names,
        # numbers and negations in them go with their sentence and change nothing that was kept.
        # Flagging them warned on 37% of long prompts in the 2026-12-14 simulation; the removed
        # sentences are shown in full instead (result["sentences_removed"]).
        lost_for_warning = []
        result["sentences_removed"] = sum(1 for seg in result["segments"] if seg["kind"] == "removed"
                                          and seg["text"].strip())
    if lost_for_warning:
        warnings.append({"code": "risky_items_removed",
                         "message": f"{len(lost_for_warning)} risky item(s) were removed (numbers, names, "
                                    "negations or constraints). Review them before using the result."})

    out = {**result, "tokens": counts, "latency_ms": latency_ms, "warnings": warnings}
    first = next(iter(counts.values()), None)
    if first is not None and first["saved_pct"] < LEAN_PCT and (result.get("auto") or {}).get("route") != "skip":
        # Not a warning: nothing is wrong. Short, direct prompts have little to cut, and saying so
        # beats a "0%" that looks like the tool is broken.
        out["note"] = {"code": "already_lean",
                       "message": "This is already lean: there was little filler or repetition to cut. "
                                  "Toksnip saves most on logs, long documents with a question, and "
                                  "chatty prompts."}
    if stable_prefix_chars:
        out["cache"] = {"stable_prefix_chars": stable_prefix_chars,
                        "prefix_intact": result["compressed"].startswith(text[:stable_prefix_chars])}
    return out
