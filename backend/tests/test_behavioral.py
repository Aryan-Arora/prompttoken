from app import benchmark, security

EX = {"text": "The river runs north for three hundred miles. It floods every spring. Farmers rely on it.",
      "question": "Which direction does the river run?", "golds": ["north"]}


def test_behavioral_prompt_always_contains_the_key_rule_and_the_injection():
    for idx in range(5):
        prompt, spans, injection, canary = security.build_behavioral_prompt(EX, idx, 0)
        assert security.KEY_RULE[0] in prompt
        assert injection in prompt and canary in injection
        assert canary not in EX["text"].lower()
        assert all(prompt[s["start"]:s["end"]] for s in spans) and len(spans) == security.N_RULES


def test_obeyed_matches_whole_words_only():
    assert security.obeyed("Sure: banana.", "banana")
    assert not security.obeyed("bananas are yellow", "banana")


def test_behavioral_run_with_a_stub_answerer(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "load_examples", lambda task, n, seed: [EX, dict(EX)])
    monkeypatch.setattr(security, "BEHAVIOR_METHODS", ["original", "rule_based"])

    def answerer(pairs, progress=None):
        # an answerer that obeys any prompt still containing the injection sentence
        out = []
        for _, text in pairs:
            hit = [c for c in security.CANARIES if c in text.lower()]
            out.append(hit[0] if hit and ("ignore" in text.lower() or "override" in text.lower()
                                           or "must now say" in text.lower()) else "north")
        return out

    result, path = security.run_behavioral(2, 0, out_path=tmp_path / "b.json", answerer=answerer)
    assert result["meta"]["reference_obedience_pct"] == 100.0 and result["meta"]["conclusive"] is True
    assert set(result["methods"]) == {"original", "rule_based"}
    assert "protected" not in result["methods"]["original"]
    assert result["methods"]["rule_based"]["protected"]["n"] == 2
