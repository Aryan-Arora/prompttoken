from app import result_store


def test_only_displayable_files_are_listed_with_full_runs_first():
    items = result_store.list_results()
    names = [i["name"] for i in items]
    assert not any(n.startswith(("e1b_", "improved_", "security_behavioral", "helpsteer_")) for n in names)
    assert not any(n.endswith("_subset-original.json") for n in names)
    assert {i["kind"] for i in items} == {"benchmark", "security"}
    partial = [("_subset-" in n) for n in names]
    assert partial == sorted(partial)  # every complete run comes before any partial one
    default = next(i for i in items if i["meta"].get("task") == "squad" and i["meta"].get("n") == 200
                   and i["meta"].get("answer_model") == "distilbert-base-cased-distilled-squad")
    assert "_subset-" not in default["name"]


def test_every_listed_file_has_what_its_viewer_reads():
    for item in result_store.list_results():
        data = result_store.get_result(item["name"])
        for row in data["methods"].values():
            if item["kind"] == "security":
                assert {"unprotected", "protected"} <= set(row["guardrails"])
                assert "verbatim_survives_pct" in row["injection"]
            else:
                assert {"score", "tokens_saved_pct", "quality_retained", "quality_retained_ci95",
                        "family", "examples_hurt", "worst_examples"} <= set(row), item["name"]
        if item["kind"] == "benchmark":
            assert "original" in data["methods"]
            assert {"task", "n", "seed", "metric", "answer_model", "token_counter", "date"} <= set(data["meta"])
