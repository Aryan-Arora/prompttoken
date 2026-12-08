import json

from app import quality_judge as qj


def test_spearman_handles_ties_and_direction():
    assert abs(qj.spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1.0) < 1e-9
    assert abs(qj.spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1.0) < 1e-9
    assert qj.spearman([1, 1, 1], [1, 2, 3]) == 0.0


def test_calibration_flags_a_useless_judge():
    rows = [{"prompt": f"p{i}", "response": f"r{i}", "helpfulness": i % 5} for i in range(60)]
    good = qj.calibrate(rows, lambda pairs: [float(r["helpfulness"]) for r in rows], seed=0)
    bad = qj.calibrate(rows, lambda pairs: [2.0 + 0.001 * (i * 7 % 11) for i in range(60)], seed=0)
    assert good["usable"] and good["spearman_vs_human_helpfulness"] > 0.999
    assert not bad["usable"]


def test_evaluate_scores_against_the_original_prompt(monkeypatch):
    rows = [{"prompt": "Please explain the function of the heart in two sentences. " * 3, "response": "", "helpfulness": 3}]
    seen = []

    def judge(pairs, progress=None):
        seen.extend(pairs)
        return [3.0 if "heart" in reply else 1.0 for _, reply in pairs]

    answerer = lambda pairs, progress=None: [("heart " if "explain" in t else "other ") for _, t in pairs]
    compressed, scores, tokens = qj.evaluate(rows, 0, answerer, judge, names=["rule_based", "random_drop_aggressive"])
    assert all(request == rows[0]["prompt"] for request, _ in seen)  # judged against the original request
    assert set(scores) == {"original", "rule_based", "random_drop_aggressive"}
    rep = qj.report(rows, scores, tokens, 0)
    assert rep["original"]["judge_score_retained"] == 1.0
    assert rep["random_drop_aggressive"]["tokens_saved_pct"] > 0
