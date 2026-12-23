import pytest

from app import frontier_eval


def test_provider_and_estimate():
    assert frontier_eval.provider_of("claude-sonnet-5-5") == "anthropic"
    assert frontier_eval.provider_of("gpt-5-mini") == "openai"
    cost = frontier_eval.estimate("gpt-5-mini", ["a b c", "a b c", "d"])
    assert cost["calls"] == 2 and cost["estimated_dollars"] is not None
    assert frontier_eval.estimate("unknown-model", ["x"])["estimated_dollars"] is None


def test_never_spends_without_yes_and_a_budget(monkeypatch):
    monkeypatch.setattr("app.prose_eval.load_split", lambda split: [{"prompt": "Write two words."}])
    monkeypatch.setattr(frontier_eval, "answer", lambda *a: pytest.fail("must not call the provider"))
    with pytest.raises(SystemExit, match="--yes"):
        frontier_eval.run("gpt-5-mini")
    monkeypatch.setattr(frontier_eval, "estimate", lambda model, texts: {"calls": 1, "input_tokens": 9,
                                                                         "estimated_dollars": 3.0})
    with pytest.raises(SystemExit, match="max-dollars"):
        frontier_eval.run("gpt-5-mini", yes=True, max_dollars=2)
    monkeypatch.setattr(frontier_eval, "estimate", lambda model, texts: {"calls": 1, "input_tokens": 9,
                                                                         "estimated_dollars": None})
    with pytest.raises(SystemExit, match="unknown"):
        frontier_eval.run("some-new-model", yes=True, max_dollars=100)
    assert frontier_eval.run("gpt-5-mini", dry_run=True)[1] is None
