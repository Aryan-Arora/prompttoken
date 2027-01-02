"""The faster searches have to give the answers of the plain ones they replaced."""
import random
from difflib import SequenceMatcher

from app import compressor, risk


def test_alignment_is_the_same_as_difflib():
    chance = random.Random(3)
    for size in range(300):
        words = ["the", " ", "not", "42", "नमस्ते", "😀", "."][:chance.randint(1, 7)]
        a, b = ([chance.choice(words) for _ in range(chance.randint(0, size // 3))] for _ in range(2))
        assert compressor._opcodes(a, b) == SequenceMatcher(None, a, b, autojunk=False).get_opcodes()


def test_removed_names_and_numbers_are_found_the_same_way():
    removed = "Ask Alice and Bob about port 8080. Never stop K9 or ſtart 42."
    for left in ("ask ALICE about 80801", "bob, 8080 and k9", "Never ſtop Bob 42", ""):
        lost = risk.find_lost(left, [{"kind": "removed", "text": removed}])
        assert {item["token"] for item in lost} == {
            token for token in risk.risky_tokens(removed) if not risk._present(token, left)}


def test_duplicates_still_merge_only_when_their_facts_agree():
    text = "Send the report to the sales team. Alice owns port 8080 on the server. " \
           "Alice owns port 9090 on the server. Send the report to the sales team."
    compressed = compressor.compress(text)["compressed"]
    assert compressed.count("Send the report") == 1
    assert "8080" in compressed and "9090" in compressed
