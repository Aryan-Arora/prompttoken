"""Ranking logic with a stand-in model, so no download or GPU is needed."""
from app import ranker


def fake(monkeypatch, word="price"):
    monkeypatch.setattr(
        ranker, "relevance",
        lambda key, query, passages, device=None: tuple(0.9 if word in p else 0.1 for p in passages),
    )


TEXT = "The shop opened in May. The price was forty dollars. It rained a lot. Dogs bark at night."


def test_keeps_the_relevant_sentence_within_budget(monkeypatch):
    fake(monkeypatch)
    out = ranker.select(TEXT, "How much did it cost?", "aggressive")["compressed"]
    assert "The price was forty dollars." in out
    assert len(out.split()) < len(TEXT.split())


def test_protected_span_is_never_dropped(monkeypatch):
    fake(monkeypatch)
    start = TEXT.index("Dogs bark")
    span = {"start": start, "end": len(TEXT)}
    out = ranker.select(TEXT, "cost?", "aggressive", [span])["compressed"]
    assert "Dogs bark at night." in out


def test_keep_above_stops_cutting_relevant_sentences(monkeypatch):
    fake(monkeypatch, word=" ")  # everything is "relevant"
    assert ranker.select(TEXT, "cost?", "aggressive", keep_above=0.5)["compressed"] == TEXT


def test_context_modes_reset_at_paragraphs():
    units = ranker.sentence_units("Ann: She sings. She runs.\n\nBob: He naps.", [])
    lead = ranker.contextualise(units, "lead")
    assert lead[1].startswith("Ann:")
    assert not lead[-1].startswith("Ann:")


def test_two_models_are_averaged(monkeypatch):
    monkeypatch.setattr(
        ranker, "relevance",
        lambda key, query, passages, device=None: tuple((1.0 if key == "a" else 0.0) for _ in passages),
    )
    units = ranker.sentence_units(TEXT, [])
    assert ranker.scores_for(units, "q", "a+b") == [0.5] * len(units)
