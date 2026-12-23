from app import aggregate_seeds as agg


def _run(seed, ret):
    methods = {"original": {"score": 0.9}, "m": {"quality_retained": ret, "tokens_saved_pct": 30.0,
                                                  "quality_retained_ci95": [ret - 0.02, ret + 0.02]}}
    return (f"f{seed}.json", {"meta": {"n": 10, "seed": seed}, "methods": methods})


def test_summary_reports_mean_and_range_over_seeds():
    runs = {0: _run(0, 0.90), 1: _run(1, 0.80), 2: _run(2, 0.85)}
    seeds, rows = agg.summarise(runs)
    assert seeds == [0, 1, 2] and abs(rows[0]["retained_mean"] - 0.85) < 1e-9
    assert (rows[0]["retained_min"], rows[0]["retained_max"]) == (0.80, 0.90)
    assert "| m | 30.0 | 85.0% | 80.0-90.0% | 78-92% |" in agg.markdown(seeds, rows, runs)
