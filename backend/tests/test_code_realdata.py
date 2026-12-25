"""Failures found by the real-data trial of 2026-12-19 (381 randomly sampled prompts: ChatGPT coding
prompts from WildChat, Python files, GitHub PR diffs and CI logs). Each test is a small example
written for Toksnip that reproduces one failure; the sampled data itself is not committed.
"""
import ast

from app import code, compressor, logs, services


def auto(text, level="medium"):
    return services.compress_prompt(text, method="auto", level=level, tokenizer_ids=["gpt-4o"])["compressed"]


def test_diff_headers_and_blank_context_lines_survive():
    diff = (
        "diff --git a/db/002_stats.sql b/db/002_stats.sql\n"
        "new file mode 100644\n"
        "index 0000000..3b18e51\n"
        "--- /dev/null\n"
        "+++ b/db/002_stats.sql\n"
        "@@ -0,0 +1,6 @@\n"
        "+create or replace function public.admin_stats()\n"
        "+returns json\n"
        "+set search_path = public\n"
        "+as $$\n"
        "+  select json_build_object('users', count(*)) from users;\n"
        "+$$ language sql;\n"
        "diff --git a/docs/guide.md b/docs/guide.md\n"
        "index 1a2b3c4..5d6e7f8 100644\n"
        "--- a/docs/guide.md\n"
        "+++ b/docs/guide.md\n"
        "@@ -1,4 +1,5 @@\n"
        " # Guide\n"
        " \n"
        "+We checked every price against the vendor's own page. We checked it again in March.\n"
        " Prices change often, so check before you buy.\n"
        " \n"
    )
    assert auto(diff, "light") == diff
    # Above light, only context lines go, and the header counts follow (app/code_shrink.py).
    trimmed = diff.replace("@@ -1,4 +1,5 @@\n # Guide\n \n", "@@ -2,2 +2,3 @@\n \n").replace("you buy.\n \n", "you buy.\n")
    for level in ("medium", "aggressive"):
        assert auto(diff, level).rstrip("\n") == trimmed.rstrip("\n")


def test_python_file_with_licence_header_and_dotted_if_is_byte_identical():
    source = (
        "#   Copyright 2015 Example Team\n"
        "#\n"
        "#   Licensed under the Apache License, Version 2.0 (the \"License\");\n"
        "#       http://www.apache.org/licenses/LICENSE-2.0\n"
        "\n"
        "import os\n"
        "\n"
        "ARCH = 'arm'\n"
        "CROSS_TOOL = 'gcc'\n"
        "\n"
        "if os.getenv('RTT_CC'):\n"
        "    CROSS_TOOL = os.getenv('RTT_CC')\n"
        "\n"
        "if CROSS_TOOL == 'gcc':\n"
        "    PLATFORM = 'gcc'\n"
        "\n"
        "if os.getenv('RTT_CC'):\n"
        "    print('cross tool set from the environment')\n"
    )
    out = auto(source)
    assert out == source
    assert ast.dump(ast.parse(out)) == ast.dump(ast.parse(source))


def test_makefile_recipes_are_code():
    text = (
        "Why does make test-cov fail on CI but pass locally?\n\n"
        "test:  ##@Testing Run the tests\n"
        "\tmake db && $(TEST)\n\n"
        "test-cov:  ##@Testing Run the tests with coverage\n"
        "\tmake db && $(TEST) --cov=$(APP) --cov-report html --cov-fail-under=70\n\n"
        "clean:  ##@Code Remove build files\n"
        "\trm -fr *.egg-info dist\n"
    )
    spans = code.find_code_spans(text)
    recipe = text.index("--cov-fail-under")
    assert any(s["start"] <= recipe < s["end"] for s in spans)
    assert "--cov-fail-under=70" in auto(text, "aggressive")


def test_jupyter_traceback_keeps_its_spacing():
    text = (
        "I get this error, fix it please:\n\n"
        "ValueError                                Traceback (most recent call last)\n"
        "Cell In[4], line 12\n"
        "     10 for d in [0.1, 0.2]:\n"
        "---> 12     model.fit(X, y, splits=1)\n"
        "File ~/lib/python3.11/site-packages/sklearn/model_selection/_split.py:297, in KFold.__init__(self, n_splits)\n"
        "    296 \n"
        "    297         if n_splits <= 1:\n"
        "--> 298             raise ValueError('k-fold needs at least two splits')\n"
        "ValueError: k-fold needs at least two splits\n"
    )
    out = auto(text)
    trace = text[text.index("ValueError  "):]
    assert trace in out


def test_coloured_test_output_goes_to_the_logs_route():
    esc = "\x1b"
    lines = []
    for i in range(12):
        lines.append(f"{esc}[32m ✓ {esc}[39m src/case_{i}.test.ts {esc}[2m(3 tests){esc}[22m")
    lines.append(f"{esc}[41m{esc}[1m FAIL {esc}[22m{esc}[49m src/parse.test.ts > parses dates")
    lines.append(f"{esc}[31m{esc}[1mError{esc}[22m: expected 2 to be 3{esc}[39m")
    text = "\n".join(lines) + "\n"
    assert logs.looks_like_tool_output(text)
    out = services.compress_prompt(text, method="auto", level="medium", tokenizer_ids=["gpt-4o"])
    assert out["auto"]["route"] == "logs"
    assert "expected 2 to be 3" in out["compressed"]


def test_pip_output_goes_to_the_logs_route_and_keeps_every_error():
    block = (
        "Collecting pandas (from -r requirements.txt (line 2))\n"
        "  Using cached pandas-2.2.1.tar.gz (4.4 MB)\n"
        "  Installing build dependencies ... error\n"
        "  error: subprocess-exited-with-error\n"
        "  Getting requirements to build wheel ... done\n"
        "  Preparing metadata (pyproject.toml) ... done\n"
    )
    text = block * 3 + "ERROR: Could not build wheels for pandas, which is required to install pyproject.toml-based projects\n"
    assert logs.looks_like_tool_output(text)
    out = auto(text)
    assert "error: subprocess-exited-with-error" in out
    assert "ERROR: Could not build wheels for pandas" in out


def test_repeated_error_lines_are_not_merged_as_duplicates():
    text = ("The build printed this twice. Error: could not connect to the database at port 5432 after retries. "
            "We restarted the server and tried again. "
            "Error: could not connect to the database at port 5432 after many retries. "
            "What should we check first?")
    out = compressor.compress(text, [])["compressed"]
    assert out.count("Error: could not connect") == 2


def test_colour_codes_do_not_hide_an_error_word():
    sig = compressor._signature("\x1b[31m\x1b[1mError\x1b[22m: Snapshot mismatched for review 1\x1b[39m")
    assert sig["error"]
    assert compressor._signature("^[[31mError^[[39m: Snapshot mismatched for review 2")["error"]


def test_raise_with_curly_quotes_is_code():
    assert code._is_code("raise ParserException(‘Map not properly terminated with “}”’)")
