"""Text that is all filler comes back unchanged. The Mac app pastes the result over the selection,
so an empty result would delete what the user wrote."""
import pytest

from app.services import compress_prompt


@pytest.mark.parametrize("method", ["auto", "rules"])
@pytest.mark.parametrize("text", ["Hello", "Hi!", "Please", "Thanks in advance.", "Thank you so much!\n"])
def test_all_filler_text_is_left_unchanged(text, method):
    result = compress_prompt(text, method=method, tokenizer_ids=["gpt-4o"])
    assert result["compressed"] == text
    assert result["removed"] == [] and result["lost"] == []
    assert result["tokens"]["gpt-4o"]["saved"] == 0


def test_filler_around_a_request_is_still_removed():
    result = compress_prompt("Hello! Summarise the report. Thanks in advance.", method="rules")
    assert result["compressed"].strip() == "Summarise the report."


def test_blank_text_is_still_accepted():
    assert not compress_prompt("  \n ", method="rules")["compressed"].strip()
