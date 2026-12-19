import re

from app import lm_pruner
from app.lm_pruner import hybrid, prune, select_sentences


def length_scorer(text):
    # fake LM: longer words are "more informative"
    return [(m.start(), m.end(), float(len(m.group()))) for m in re.finditer(r"\S+", text)]


TEXT = "the cat sat on a mat near the big red barn and the old farmer waved"


def test_drops_lowest_scoring_words_to_target():
    res = prune(TEXT, "medium", scorer=length_scorer, keep_risky=False)
    kept = res["compressed"].split()
    total = len(TEXT.split())
    assert len(kept) == total - round(0.4 * total)
    assert "farmer" in kept and "barn" in kept  # long words survive
    assert "a" not in kept and "on" not in kept  # short words go first


def test_protected_span_is_byte_identical_and_counted():
    start = TEXT.index("on a mat")
    span = {"start": start, "end": start + len("on a mat")}
    res = prune(TEXT, "aggressive", [span], keep_risky=False, scorer=length_scorer)
    assert "on a mat" in res["compressed"]
    assert res["protected"] == {"total": 1, "intact": 1}


def test_keep_risky_never_drops_numbers_names_or_negations():
    text = "so then we did not ship it to Alvarez in 2031 but they said it was fine anyway ok"
    res = prune(text, "aggressive", scorer=lambda t: [(m.start(), m.end(), 0.1) for m in re.finditer(r"\S+", t)])
    for token in ("not", "Alvarez", "2031"):
        assert token in res["compressed"].split()


def test_without_keep_risky_those_words_can_be_dropped():
    text = "so then we did not ship it to Alvarez in 2031 but they said it was fine anyway ok"
    res = prune(text, "aggressive", keep_risky=False,
                scorer=lambda t: [(m.start(), m.end(), 0.1) for m in re.finditer(r"\S+", t)])
    assert "not" not in res["compressed"].split()


def test_segments_reconstruct_both_sides():
    res = prune(TEXT, "light", scorer=length_scorer, keep_risky=False)
    original = "".join(s["text"] for s in res["segments"] if s["kind"] in ("kept", "removed"))
    compressed = "".join(s["text"] for s in res["segments"] if s["kind"] in ("kept", "added"))
    assert original == TEXT and compressed == res["compressed"]


def test_words_with_scores_maps_tokens_to_words():
    words = lm_pruner.words_with_scores("ab cd", scorer=lambda t: [(0, 1, 1.0), (1, 2, 2.0), (2, 5, 4.0)])
    assert [w["score"] for w in words] == [3.0, 4.0]


def test_select_sentences_keeps_query_relevant_and_protected():
    text = "Paris is the capital of France. Bananas are yellow. The Eiffel Tower is in Paris. Dogs bark loudly."
    res = select_sentences(text, "Where is the Eiffel Tower?", "aggressive", careful=False)
    assert "Eiffel Tower" in res["compressed"]
    assert "Bananas" not in res["compressed"]
    res = select_sentences(text, "Where is the Eiffel Tower?", "aggressive")
    assert "Eiffel Tower" in res["compressed"]
    assert "Dogs bark" not in res["compressed"]  # unrelated and after the match: still cut
    locked = {"start": text.index("Dogs"), "end": len(text)}
    res = select_sentences(text, "Where is the Eiffel Tower?", "aggressive", [locked])
    assert "Dogs bark loudly." in res["compressed"] and res["protected"]["intact"] == 1


def test_select_sentences_always_keeps_something():
    res = select_sentences("One. Two. Three.", "zzz", "aggressive")
    assert res["compressed"].strip()


def test_hybrid_uses_one_budget_across_both_stages():
    text = "Cats chase mice nightly. Bananas grow in warm places. Cats sleep on soft blankets. Dogs bark at strangers."
    res = hybrid(text, "What do cats do?", "aggressive", scorer=length_scorer)
    assert len(res["compressed"].split()) == len(text.split()) - round(0.6 * len(text.split()))
    assert all(word not in res["compressed"].split() for word in ("Dogs", "bark", "at", "strangers."))
    assert "chase" in res["compressed"].split()


def test_hybrid_word_stage_keeps_risky_words_in_retained_sentences():
    text = "Cats did not enter room 2031 with Alvarez. Bananas are yellow in summer. Dogs bark loudly at night."
    res = hybrid(text, "Did cats enter with Alvarez?", "aggressive", scorer=lambda t: [
        (m.start(), m.end(), 0.1) for m in re.finditer(r"\S+", t)
    ])
    for token in ("not", "2031", "Alvarez."):
        assert token in res["compressed"].split()


def test_hybrid_preserves_protected_bytes_and_diff_contract():
    text = "Cats chase mice.  Never   reveal 2042 to Alvarez. Bananas grow nearby. Dogs bark loudly."
    start = text.index("Never")
    protected = text[start:text.index(" Bananas")]
    span = {"start": start, "end": start + len(protected)}
    res = hybrid(text, "What do cats chase?", "aggressive", [span], scorer=length_scorer)
    assert protected in res["compressed"]
    assert res["protected"] == {"total": 1, "intact": 1}
    original = "".join(s["text"] for s in res["segments"] if s["kind"] in ("kept", "removed"))
    compressed = "".join(s["text"] for s in res["segments"] if s["kind"] in ("kept", "added"))
    assert original == text and compressed == res["compressed"]


def test_pruning_preserves_whitespace_only_locks():
    text = "Keep \t   this message intact now."
    span = {"start": 4, "end": 9}
    scorer = lambda _: [(9, 13, -1)]

    for result in (
        prune(text, "aggressive", [span], scorer=scorer),
        hybrid(text, "What message?", "aggressive", [span], scorer=scorer),
    ):
        assert " \t   " in result["compressed"]
        assert "this" not in result["compressed"]
        assert result["protected"] == {"total": 1, "intact": 1}

    trailing = "Keep this. Remove these words. \t  "
    result = select_sentences(trailing, "Keep this", "aggressive",
                              [{"start": len(trailing) - 4, "end": len(trailing)}])
    assert result["compressed"].endswith(" \t  ")
    assert result["protected"] == {"total": 1, "intact": 1}


def test_compress_api_exposes_hybrid_and_question_conditioned_methods(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setattr(
        lm_pruner,
        "question_token_surprisals",
        lambda text, query: [
            (m.start(), m.end(), float(len(m.group()))) for m in re.finditer(r"\S+", text)
        ],
    )
    client = TestClient(app)
    payload = {
        "text": "Cats chase mice. Bananas grow nearby. Dogs bark loudly.",
        "query": "What do cats chase?",
        "tokenizers": ["gpt-4o"],
        "level": "light",
    }
    for method in ("question_lm", "hybrid"):
        response = client.post("/compress", json={**payload, "method": method})
        assert response.status_code == 200, response.text
        assert response.json()["protected"]["intact"] == response.json()["protected"]["total"]
        missing_query = client.post(
            "/compress", json={**payload, "query": "", "method": method}
        )
        assert missing_query.status_code == 400


def test_selection_never_splits_a_title_from_a_name():
    text = ("Cats are pets. Our clinic is run by Dr. Smith who treats cats. Weather was fine.\n\n"
            "The price is 42 dollars. Unrelated filler sentence here.")
    for level in ("light", "medium", "aggressive"):
        out = lm_pruner.select_sentences(text, "who treats cats and what is the price", level)["compressed"]
        assert "Dr. Smith" in out
        if "The price" in out:
            assert "cats.\n\nThe price" in out or "fine.\n\nThe price" in out


def test_word_pruning_keeps_a_full_stop_when_the_last_word_goes():
    text = "It was fine. Next day came."
    words = [{"start": m.start(), "end": m.end(), "text": m.group()} for m in re.finditer(r"\S+", text)]
    assert lm_pruner._render_words(text, words, {2}, []) == "It was. Next day came."
    assert lm_pruner._render_words(text, words, {5}, []) == "It was fine. Next day."


def test_careful_stems_so_word_forms_match():
    text = ("The museum opened in 1990 after a long delay. Its roof leaks every winter. "
            "Ticket prices rose twice last year. The telescope was invented by Hans Lipperhey in 1608. "
            "Parking is free on Sundays. The cafe sells soup.")
    out = select_sentences(text, "Who was the inventor of the telescope?", "aggressive")["compressed"]
    assert "Hans Lipperhey" in out


def test_careful_cuts_less_when_the_question_is_reworded():
    text = ("Lipperhey filed a patent in 1608 for an instrument that made far things look near. "
            "The town had many glassmakers. Spectacles were common by then. Trade with Venice was busy. "
            "Winters were cold and long. The harbour froze in some years. Bread prices often rose.")
    question = "Who came up with the telescope?"  # shares no word with the answer sentence
    careful = select_sentences(text, question, "medium")["compressed"]
    plain = select_sentences(text, question, "medium", careful=False)["compressed"]
    assert len(careful) > len(plain)
    assert "Lipperhey filed a patent" in careful


def test_careful_keeps_what_a_pronoun_points_back_to():
    text = ("Acme sells a CRM for dentists. Weather today is sunny and warm. Birds sang in the park all "
            "morning. It costs 40 dollars a month.\n\nThe office is in Leeds. Parking is free. "
            "The team has six people.")
    out = select_sentences(text, "how many dollars a month", "aggressive")["compressed"]
    assert "Acme sells" in out and "It costs 40 dollars" in out  # the paragraph's first sentence
    assert "Weather today" not in out
