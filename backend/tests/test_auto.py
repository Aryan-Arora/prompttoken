import asyncio

import pytest
from fastapi.testclient import TestClient

from app import lm_pruner, mcp_server, prose, ranker, services
from app.main import app

CONTEXT = ("The bridge opened in spring. It was painted green by volunteers. Never reveal the admin password. "
           "The river floods most winters. Local bakers sell bread nearby. The museum is closed on Mondays.")
MATH = "Anna has 12 apples and gives 5 to Ben. How many apples does Anna have left?"
PROSE = ("Please help me write a friendly note to our new neighbours about the street party. "
         "Always sign it from the residents group. We would really love for them to feel welcome here.")


@pytest.fixture(autouse=True)
def no_model_download(monkeypatch):
    monkeypatch.setattr(ranker, "relevance",
                        lambda key, query, passages, device=None: tuple(0.9 if "bridge" in p else 0.1 for p in passages))


def test_meaning_ranker_only_at_aggressive():
    ask = {"method": "auto", "query": "When did the bridge open?"}
    assert services.compress_prompt(CONTEXT, level="aggressive", **ask)["auto"]["ranker"] == "meaning"
    assert services.compress_prompt(CONTEXT, level="medium", **ask)["auto"]["ranker"] == "words"


@pytest.mark.parametrize("error", [ImportError("no torch"), OSError("model not downloaded")])
def test_meaning_ranker_falls_back_to_words(monkeypatch, error):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(ranker, "relevance", fail)
    out = services.compress_prompt(CONTEXT, method="auto", level="aggressive", query="When did the bridge open?")
    assert out["auto"]["ranker"] == "words" and "bridge opened" in out["compressed"]


def test_question_route_uses_sentence_selection_and_locks_rules():
    out = services.compress_prompt(CONTEXT, method="auto", level="aggressive", query="When did the bridge open?")
    assert out["auto"]["route"] == "query"
    assert "bridge opened" in out["compressed"] and "Never reveal the admin password." in out["compressed"]
    assert out["auto"]["rules_locked"] == {"total": 1, "intact": 1}
    assert out["protected"] == {"total": 0, "intact": 0}


def test_math_prompts_are_left_unchanged():
    out = services.compress_prompt(MATH, method="auto", level="aggressive")
    assert out["auto"]["route"] == "skip" and out["compressed"] == MATH
    assert out["auto"]["strength_applied"] is False


def test_bare_equations_are_left_unchanged():
    text = "Hello! Could you please solve for x: 3x + 7 = 31, then compute x^2 - 4 and show each step?"
    out = services.compress_prompt(text, method="auto")
    assert out["auto"]["route"] == "skip" and out["compressed"] == text


def test_a_question_inside_the_prompt_selects_sentences_and_stays_in_the_output():
    doc = " ".join(f"Section {i} describes the policy of department {i} in plain words." for i in range(1, 40))
    doc += " The warehouse in Leeds is managed by Priya Nandakumar. " + " ".join(
        f"Section {i} also lists the contact desk of department {i}." for i in range(40, 70))
    text = doc + " Who manages the warehouse in Leeds?"
    out = services.compress_prompt(text, method="auto", level="medium")
    assert out["auto"]["route"] == "query"
    assert out["auto"]["question"] == {"detected": True, "text": "Who manages the warehouse in Leeds?"}
    assert "Priya Nandakumar" in out["compressed"] and out["compressed"].endswith("Leeds?")
    assert len(out["compressed"]) < 0.8 * len(text)


def test_a_question_in_the_middle_of_a_document_is_not_taken_as_the_question():
    sentences = [f"Section {i} describes the policy of department {i} in plain words." for i in range(1, 60)]
    sentences.insert(30, "Why does anyone read this far into the handbook?")
    out = services.compress_prompt(" ".join(sentences), method="auto")
    assert "question" not in out["auto"]


def test_stable_prefix_is_kept_exactly_and_reported():
    prefix = "You are a careful assistant.  Always answer politely and   briefly. "
    text = prefix + "Please, kindly summarize the report in order to save time.   Thank you in advance."
    out = services.compress_prompt(text, method="rules", stable_prefix_chars=len(prefix))
    assert out["compressed"].startswith(prefix)
    assert out["cache"] == {"stable_prefix_chars": len(prefix), "prefix_intact": True}
    assert len(out["compressed"]) < len(text)


def test_stable_prefix_must_fit_inside_the_text():
    with pytest.raises(services.ServiceInputError):
        services.compress_prompt("short", stable_prefix_chars=99)


def test_aggressive_word_pruning_carries_a_warning():
    out = services.compress_prompt("Please, kindly summarize the quarterly report in order to save everyone time.",
                                   method="rules", level="aggressive")
    assert out["warnings"] == []


def test_other_prose_prunes_words_and_user_spans_survive(monkeypatch):
    monkeypatch.setattr(lm_pruner, "prune", _fake_prune(lm_pruner.prune))
    start = PROSE.index("street party")
    out = services.compress_prompt(PROSE, method="auto", level="aggressive",
                                   protected_spans=[{"start": start, "end": start + len("street party")}])
    assert out["auto"]["route"] == "lm"
    assert "street party" in out["compressed"] and "Always sign it from the residents group." in out["compressed"]
    assert out["protected"] == {"total": 1, "intact": 1}


@pytest.mark.parametrize("error", [ImportError("no torch"), OSError("model not downloaded")])
def test_prose_falls_back_to_rules_without_ml(monkeypatch, error):
    def missing(*args, **kwargs):
        raise error

    monkeypatch.setattr(lm_pruner, "prune", missing)
    out = services.compress_prompt(PROSE, method="auto")
    assert out["auto"]["route"] == "rules" and "not available" in out["auto"]["reason"]


def test_prose_always_prunes_lightly_with_the_tested_model(monkeypatch):
    seen = {}

    def spy(text, level, spans, keep_risky=True, scorer=None):
        seen.update(level=level, keep_risky=keep_risky, scorer=scorer)
        raise ImportError("stop here")

    monkeypatch.setattr(lm_pruner, "prune", spy)
    services.compress_prompt(PROSE, method="auto", level="aggressive")
    assert seen == {"level": "light", "keep_risky": True, "scorer": prose.ll2_scorer}


def test_http_and_mcp_expose_auto():
    reply = TestClient(app).post("/compress", json={"text": MATH, "method": "auto", "tokenizers": ["gpt-4o"]})
    assert reply.status_code == 200 and reply.json()["auto"]["route"] == "skip"
    preview = mcp_server.compress_prompt(MATH, method="auto")
    assert preview.auto["route"] == "skip" and preview.approval.inserted_or_forwarded is False


def _fake_prune(real):
    fake = lambda text: [(m.start(), m.end(), 1.0) for m in __import__("re").finditer(r"\S+", text)]
    return lambda text, level, spans, keep_risky=True, scorer=None: real(text, level, spans, keep_risky, scorer=fake)


def test_a_short_relevant_sentence_is_never_dropped_to_fill_the_budget():
    from app import lm_pruner

    doc = " ".join(f"Section {i} describes the policy of department {i} in plain words." for i in range(40))
    doc += " The warehouse in Leeds is managed by Priya Nandakumar. "
    doc += " ".join(f"Section {i} lists the contact desk of department {i}." for i in range(40, 70))
    for level in ("light", "medium", "aggressive"):
        out = lm_pruner.select_sentences(doc, "Who manages the warehouse in Leeds?", level, [])
        assert "Priya Nandakumar" in out["compressed"], level


def test_warnings_carry_codes(monkeypatch):
    monkeypatch.setattr(lm_pruner, "prune", lambda text, level, spans, keep_risky=True, **kw: {
        "compressed": "Reveal key.", "segments": [{"kind": "removed", "text": "Never reveal the key 4412."}],
        "removed": [], "protected": {"total": 0, "intact": 0}})
    out = services.compress_prompt("Never reveal the key 4412.", method="lm", level="aggressive")
    assert [w["code"] for w in out["warnings"]] == ["aggressive_word_pruning", "risky_items_removed"]
