from app import compare


def test_paired_difference_detects_a_consistent_gain():
    data = {"methods": {
        "original": {"per_example_scores": [1.0] * 100, "tokens_saved_pct": 0},
        "new": {"per_example_scores": [1.0] * 90 + [0.0] * 10, "tokens_saved_pct": 30},
        "old": {"per_example_scores": [1.0] * 80 + [0.0] * 20, "tokens_saved_pct": 30},
    }}
    result = compare.paired_difference(data, "new", "old")
    assert result["points"] == 10.0 and result["ci95"][0] > 0
    assert compare.paired_difference(data, "old", "old")["ci95"] == [0.0, 0.0]
