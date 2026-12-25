"""A document that repeats itself must not hang the preview's word diff."""
import subprocess
import sys

import pytest


SENTENCE = "The menu changes every Monday and Friday. "


@pytest.mark.parametrize("a, b", [(300, 160), (160, 300), (400, 400)])
def test_the_windowed_diff_ends_and_loses_nothing(a, b):
    # In its own process, so that an endless loop fails the test instead of blocking the suite.
    code = f"""
from app import compressor
old, new = ({SENTENCE!r} * {a}).split(" "), ({SENTENCE!r} * {b}).split(" ")
left, right = [], []
def emit(kind, words):
    if kind != "added": left.extend(words)
    if kind != "removed": right.extend(words)
compressor._windowed(old, new, emit)
assert left == old and right == new
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)


def test_a_repeated_document_with_a_question_finishes():
    code = f"""
from app import services
r = services.compress_prompt({SENTENCE!r} * 300, tokenizer_ids=[], method="auto", level="medium", query="When does the menu change?")
assert r["compressed"].strip()
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)
