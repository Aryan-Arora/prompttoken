from app import question_overlap as q


def test_overlap_flags_mark_question_terms_only():
    words = [{"text": "The"}, {"text": "Denver"}, {"text": "Broncos,"}, {"text": "won"}]
    assert q.overlap_flags("", "Which team did the Broncos beat?", words) == [False, False, True, False]


def test_select_dropped_respects_locks_and_budget():
    words = [{"score": s} for s in (5, 1, 4, 2, 3)]
    dropped = q.select_dropped("", words, "medium", [False, True, False, False, False])
    assert dropped == {3, 4}  # 40% of 5 words = 2; word 1 is cheapest but locked
    assert q.select_dropped("", words, "aggressive", [True] * 5) == set()


def test_verdict_labels():
    def part_b(unlocked, locked, ci_u, ci_l):
        out = {}
        for lvl in q.LEVELS:
            out[f"question_{lvl}"] = {"quality_retained": unlocked, "quality_retained_ci95": ci_u}
            out[f"question_{lvl}_overlap_locked"] = {"quality_retained": locked, "quality_retained_ci95": ci_l}
        return out

    a = {f"overlap_prune_ratio_question_vs_blank_{l}": 2.0 for l in q.LEVELS}
    assert q.verdict(a, part_b(0.7, 0.85, [0.6, 0.75], [0.8, 0.9]))["label"] == "confirmed"
    assert q.verdict(a, part_b(0.7, 0.71, [0.6, 0.8], [0.6, 0.8]))["label"] == "rejected"
    assert q.verdict(a, part_b(0.7, 0.77, [0.6, 0.8], [0.65, 0.88]))["label"] == "inconclusive"
