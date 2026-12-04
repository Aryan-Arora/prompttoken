from app import methods, router

GSM = ("Natalia sold clips to 48 of her friends in April, and then she sold half as many clips in May. "
       "How many clips did Natalia sell altogether in April and May?")
PROSE = ("The Amazon rainforest covers much of the Amazon basin of South America and is known for its "
         "biodiversity. It spans several countries and contains the largest tropical rainforest on Earth.")


def test_math_problem_routes_to_rules_only():
    assert router.looks_like_math(GSM)
    assert router.choose(GSM)["method"] == "rules"


def test_plain_prose_is_not_math_and_uses_safe_pruning():
    assert not router.looks_like_math(PROSE)
    pick = router.choose(PROSE, level="light")
    assert pick["method"] == "lm" and pick["keep_risky"] is True and pick["level"] == "light"


def test_a_question_always_selects_query_aware_compression_even_for_numeric_text():
    assert router.choose(GSM, query="How many clips?")["method"] == "query"
    assert router.choose(PROSE, query="Where is it?")["method"] == "query"


def test_router_methods_are_registered_and_keep_protected_spans():
    ms = methods.build_methods(with_query=True)
    assert {"router_light", "router_medium", "router_aggressive"} <= set(ms)
    assert methods.family("router_medium") == "router"
    start = GSM.index("48 of her friends")
    spans = [{"start": start, "end": start + len("48 of her friends")}]
    out = ms["router_medium"](GSM, "", 0, 0, spans)
    assert "48 of her friends" in out
    # math route changes nothing but whitespace-level cleanup
    assert len(out) >= len(GSM) - 5
