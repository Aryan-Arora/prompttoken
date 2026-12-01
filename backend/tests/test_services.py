import pytest

from app import services


def test_analyze_service_combines_tokenization_and_lint():
    result = services.analyze_prompt("Please summarize this.", ["gpt-4o"])

    assert result["results"]["gpt-4o"]["count"] > 0
    assert "flags" in result["lint"]
    assert result["processing"] == {
        "local": True,
        "stored": False,
        "forwarded": False,
    }


def test_compress_service_preserves_protected_text_and_api_shape():
    text = "Please, kindly summarize the report in order to save time."
    protected = "the report"
    start = text.index(protected)
    result = services.compress_prompt(
        text,
        protected_spans=[{"start": start, "end": start + len(protected)}],
        tokenizer_ids=["gpt-4o"],
    )

    assert protected in result["compressed"]
    assert result["protected"] == {"total": 1, "intact": 1}
    assert set(result) >= {"compressed", "segments", "removed", "lost", "tokens", "latency_ms"}


def test_services_reject_empty_text():
    with pytest.raises(services.ServiceInputError, match="text must not be empty"):
        services.analyze_prompt("", ["gpt-4o"])


def test_compress_service_preserves_explicit_empty_tokenizer_list():
    result = services.compress_prompt("Please summarize this.", tokenizer_ids=[])
    assert result["tokens"] == {}
