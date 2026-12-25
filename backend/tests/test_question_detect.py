import pytest

from app.logs import is_log_line
from app.question_detect import find_log_question, find_question

DOC = " ".join(f"Sentence {i} talks about the warehouse in city {i}." for i in range(40))


def test_question_after_the_context():
    found = find_question(DOC + " Who manages the warehouse in city 7?")
    assert found["text"] == "Who manages the warehouse in city 7?"


def test_question_before_the_context():
    assert find_question("Who runs the warehouse? " + DOC)["text"] == "Who runs the warehouse?"


def test_labelled_question_anywhere_wins_and_the_last_one_is_used():
    text = "Question: first one here\n" + DOC + "\nQuestion: what is city 3 known for\n" + DOC
    assert find_question(text)["text"] == "what is city 3 known for"


def test_question_in_the_middle_is_ignored():
    text = DOC + " Is this the middle of the handbook? " + DOC
    assert find_question(text) is None


def test_short_texts_and_long_questions_are_ignored():
    assert find_question("Who manages the warehouse?") is None
    assert find_question(DOC + " " + "really " * 70 + "why?") is None


def test_the_span_matches_the_text():
    text = DOC + " Who manages the warehouse in city 7?"
    found = find_question(text)
    assert text[found["start"]:found["end"]] == found["text"]


@pytest.mark.parametrize("asked", ["what is the allowance for a desk", "Tell me how long I have to claim it."])
def test_a_last_paragraph_that_asks_without_a_question_mark(asked):
    text = DOC + "\n\n" + asked + "\n"
    found = find_question(text)
    assert found["text"] == asked and text[found["start"]:found["end"]] == asked


@pytest.mark.parametrize("ending", ["When in doubt, ask the People team.", "How to contact the People team",
                                    "Where receipts go", "Summarize this document"])
def test_ordinary_endings_are_not_questions(ending):
    assert find_question(DOC + "\n\n" + ending) is None
    assert find_question(DOC + "\nwhat is the last wrapped line") is None  # not a paragraph of its own


LOG = "\n".join(f"2026-12-20 10:00:{i % 60:02d} INFO GET /search?q={i} 200 in 4ms" for i in range(60))


def test_question_above_or_below_a_log():
    for text in (LOG + "\n\nWhy did the payments fail?", "Why did the payments fail? Here is the log:\n\n" + LOG,
                 LOG + "\nQuestion: Why did the payments fail?"):
        found = find_log_question(text, is_log_line)
        assert found["text"] == "Why did the payments fail?" == text[found["start"]:found["end"]]


def test_question_marks_inside_a_log_are_not_questions():
    assert find_log_question(LOG, is_log_line) is None
