from app.question_detect import find_question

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
