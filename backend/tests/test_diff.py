"""The before-and-after comparison must account for every character, short or long."""
import random

import pytest

from app import compressor


def rebuild(segments, drop):
    return "".join(s["text"] for s in segments if s["kind"] != drop)


def document(sentences, seed=0):
    rng = random.Random(seed)
    words = "the cat sat on a mat near the river and then it went home to sleep".split()
    return " ".join(" ".join(rng.choice(words) for _ in range(rng.randint(5, 14))).capitalize() + "."
                    for _ in range(sentences))


def pruned(text, seed=1):
    rng = random.Random(seed)
    return " ".join(w for w in text.split() if rng.random() > 0.35)


def fewer_sentences(text, seed=2):
    rng = random.Random(seed)
    return "".join(s for s in compressor._SENTENCE.findall(text) if rng.random() > 0.5)


@pytest.mark.parametrize("sentences", [20, 1500])
@pytest.mark.parametrize("shorten", [pruned, fewer_sentences, lambda t: t, lambda t: ""])
def test_segments_rebuild_both_texts(sentences, shorten):
    original = document(sentences)
    compressed = shorten(original)
    segments = compressor._diff_segments(original, compressed)
    assert rebuild(segments, "added") == original
    assert rebuild(segments, "removed") == compressed


def test_long_diff_still_marks_most_surviving_words_as_kept():
    original = document(1500)
    compressed = pruned(original)
    segments = compressor._diff_segments(original, compressed)
    kept = sum(len(s["text"]) for s in segments if s["kind"] == "kept")
    assert kept > 0.9 * len(compressed)
