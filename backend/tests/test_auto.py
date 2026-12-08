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


def test_math_route_applies_rules_only_and_keeps_every_number():
    out = services.compress_prompt(MATH, method="auto", level="aggressive")
    assert out["auto"]["route"] == "rules"
    assert "12" in out["compressed"] and "5" in out["compressed"]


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
    assert reply.status_code == 200 and reply.json()["auto"]["route"] == "rules"
    preview = mcp_server.compress_prompt(MATH, method="auto")
    assert preview.auto["route"] == "rules" and preview.approval.inserted_or_forwarded is False


def _fake_prune(real):
    fake = lambda text: [(m.start(), m.end(), 1.0) for m in __import__("re").finditer(r"\S+", text)]
    return lambda text, level, spans, keep_risky=True, scorer=None: real(text, level, spans, keep_risky, scorer=fake)
