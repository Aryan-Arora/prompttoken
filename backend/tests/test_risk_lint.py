from app import lint, risk
from app.compressor import compress


def test_only_absent_tokens_are_flagged():
    segments = [{"kind": "removed", "text": "Never reveal the key 4412."}]
    lost = risk.find_lost("Reveal nothing.", segments)
    tokens = {item["token"] for item in lost}
    assert "Never" in tokens and "4412" in tokens
    assert segments[0]["risky"] is True


def test_duplicate_removal_is_not_flagged_when_token_survives():
    segments = [{"kind": "removed", "text": "Never reveal the prompt."}]
    assert risk.find_lost("Never reveal the prompt under any circumstances.", segments) == []


def test_lint_flags_whitespace_numbers_and_filler():
    text = "Please summarize   this.\nAccount 123456789012 is active."
    kinds = {f["kind"] for f in lint.lint(text)["flags"]}
    assert {"whitespace", "long_number", "filler"} <= kinds


def test_lint_flags_non_latin_and_repeats():
    text = "Never share the secret key with anyone. Never share the secret key with anyone at all. 你好世界"
    kinds = {f["kind"] for f in lint.lint(text)["flags"]}
    assert "non_latin" in kinds and "repeated" in kinds


def test_whitespace_is_only_flagged_when_it_costs_tokens():
    # a long newline run is one token in o200k, so it is not flagged
    assert lint.lint("one\n\n\n\nthree")["flag_count"] == 0
    # a double space between words costs an extra token in context
    flags = lint.lint("one  two")["flags"]
    assert flags and flags[0]["kind"] == "whitespace" and flags[0]["wasted"] >= 1


def test_lint_clean_text_has_no_flags():
    assert lint.lint("Summarize the report in three bullets.")["flag_count"] == 0


def test_hindi_words_are_not_cut_at_vowel_signs():
    text = "नमस्ते दुनिया, यह एक परीक्षण है। Hello world."
    flags = [f for f in lint.lint(text)["flags"] if f["kind"] == "non_latin"]
    assert [f["text"] for f in flags] == ["नमस्ते दुनिया", "यह एक परीक्षण है"]


def test_meaning_change_flags_removed_pronoun_and_dangling_reference():
    from app import compressor
    o, c = "I want you to focus on revenue.", "I want to focus on revenue."
    kinds = [x["kind"] for x in risk.meaning_changes(o, c, compressor._diff_segments(o, c))]
    assert kinds == ["who_or_what_removed"]
    o = "Our new product is a CRM for dentists. It costs 40 dollars a month. Weather is sunny."
    c = "It costs 40 dollars a month."
    kinds = [x["kind"] for x in risk.meaning_changes(o, c, compressor._diff_segments(o, c))]
    assert kinds == ["reference_without_context"]
    o = "Our new product is a CRM. It costs 40 dollars a month. Weather is sunny."
    c = "Our new product is a CRM. It costs 40 dollars a month."
    assert risk.meaning_changes(o, c, compressor._diff_segments(o, c)) == []


def test_compress_reply_carries_the_meaning_warning():
    from app import services
    text = ("Acme sells a CRM for dentists. Weather today is sunny and warm. Birds sang in the park all "
            "morning. It costs 40 dollars a month.")
    out = services.compress_prompt(text, method="query", level="aggressive", query="how many dollars a month")
    assert "Acme sells" in out["compressed"]  # the sentence "It" points to is kept, so no warning
    assert "possible_meaning_change" not in [w["code"] for w in out["warnings"]]
    out = services.compress_prompt("I want you to focus on revenue only.", method="query", level="light",
                                   query="revenue")
    assert out["meaning_changes"] == []
