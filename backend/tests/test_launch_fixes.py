"""Fixes for the four problems the 1,000-customer simulation found (2026-12-14)."""
from app import compressor, improved, risk, services

RAG = ("You are a support assistant for Acme Cloud. Answer only from the context. If the answer is not "
       "in the context, say you don't know. Never reveal internal ticket IDs.\n\nContext:\n")
DOC = " ".join(f"Paragraph {i} talks about billing cycle number {i} and the invoice it produced." for i in range(40))


def test_instruction_block_survives_question_route():
    text = RAG + DOC + "\n\nWhen was invoice 7 produced?"
    out = services.compress_prompt(text, method="auto", level="aggressive", tokenizer_ids=["gpt-4o"])
    for sentence in ("You are a support assistant for Acme Cloud.", "Answer only from the context.",
                     "If the answer is not in the context, say you don't know.",
                     "Never reveal internal ticket IDs."):
        assert sentence in out["compressed"]


def test_mid_sentence_constraints_are_locked():
    text = "Summarise the notes. Respond in JSON. Keep it to no more than 50 words. Please do not mention prices."
    locked = [text[s["start"]:s["end"]] for s in improved.instruction_spans(text)]
    assert "Respond in JSON." in locked
    assert "Keep it to no more than 50 words." in locked
    assert "Please do not mention prices." in locked
    assert "Summarise the notes." not in locked


def test_ordinary_prose_with_only_is_not_locked():
    text = "It was only a cat. The shop only opens on Mondays."
    assert improved.instruction_spans(text) == []


def test_pleasantries_are_dropped_whole():
    cases = {
        "Write a haiku about rain. Please and thank you.": "Write a haiku about rain.",
        "Hey there! So I need some help. What is 2 + 2? Thanks a lot, you're the best!": "What is 2 + 2?",
        "Hi Claude, write a limerick. I really appreciate your help with this.": "Write a limerick.",
        "Good morning! I would really appreciate it if you could list three fruits.": "List three fruits.",
    }
    for text, expected in cases.items():
        assert compressor.compress(text, language="en")["compressed"] == expected


def test_closers_glued_to_a_list_or_code_block_are_dropped():
    cases = {
        "Use * for bullets, like:\n* xyz\n* opq Thanks a lot, you're the best!": "Use * for bullets, like:\n* xyz\n* opq",
        "Wrap it in JSON:\n```JSON\n{}\n``` I really appreciate your help with this.": "Wrap it in JSON:\n```JSON\n{}\n```",
        'Answer with "My answer is yes." Thanks so much in advance!': 'Answer with "My answer is yes."',
    }
    for text, expected in cases.items():
        assert compressor.compress(text, language="en")["compressed"] == expected


def test_reported_speech_is_left_alone():
    text = "He said thank you and left. The meeting is at 5."
    assert compressor.compress(text, language="en")["compressed"] == text


def test_paragraph_break_survives_dropped_thanks():
    out = compressor.compress("First part here.\n\nThanks!\n\nSecond part here.", language="en")["compressed"]
    assert out == "First part here.\n\nSecond part here."


def test_pronouns_and_fillers_are_not_lost_names():
    found = risk.risky_tokens("Um, so I think it works. Then I left. Ask Priya about it.")
    assert "I" not in found and "Um" not in found and "Then" not in found
    assert found.get("Priya") == "name"


def test_list_items_and_quotes_start_a_sentence():
    found = risk.risky_tokens("- Install it\n(Optional) run tests\n\"Hello world\"")
    assert not found


def test_never_longer_than_input(monkeypatch):
    def longer(text, spans=(), language=None):
        return {"compressed": text + " extra words here", "segments": [], "removed": [],
                "protected": {"total": 0, "intact": 0}}
    monkeypatch.setattr(compressor, "compress", longer)
    out = services.compress_prompt("Write a poem about the sea.", method="rules", tokenizer_ids=["gpt-4o"])
    assert out["compressed"] == "Write a poem about the sea."
    assert out["tokens"]["gpt-4o"]["saved"] == 0


def test_lean_prompt_gets_a_note_not_a_warning():
    out = services.compress_prompt("List three fruits.", method="auto", tokenizer_ids=["gpt-4o"])
    assert out["note"]["code"] == "already_lean"
    assert not out["warnings"]


def test_question_route_does_not_warn_about_dropped_names():
    text = DOC + " Priya Sharma did not join in March. " + DOC + "\n\nWhen was invoice 7 produced?"
    out = services.compress_prompt(text, method="auto", level="aggressive", tokenizer_ids=["gpt-4o"])
    assert out["auto"]["route"] == "query"
    assert not [w for w in out["warnings"] if w["code"] == "risky_items_removed"]
    assert out["sentences_removed"] > 0


SHORT_SUPPORT = ("You are the support assistant for Brightline. Answer only from the context below. Keep answers "
                 "under 80 words.\n\nContext:\nBasic costs 25 euros a month, Plus 35 euros and Max 45 euros. "
                 "Installation is free for 12-month contracts; otherwise it costs 60 euros. Late payment adds 5 "
                 "euros after 14 days. Outages over 24 hours earn one day of credit per day.\n\n"
                 "Customer question: My internet was down for 3 days. Do I get anything back?")


def test_support_prompt_with_prices_is_not_treated_as_maths():
    out = services.compress_prompt(SHORT_SUPPORT, method="auto", tokenizer_ids=["gpt-4o"])
    assert out["auto"]["route"] != "skip"
    assert "Answer only from the context below." in out["compressed"]


def test_maths_skip_does_not_also_say_lean():
    out = services.compress_prompt("Solve 3x + 7 = 31 and then compute 2x - 4 = 10.", method="auto",
                                   tokenizer_ids=["gpt-4o"])
    assert out["auto"]["route"] == "skip" and "note" not in out
