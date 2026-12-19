"""Code savings that keep meaning (checklist C2, first part, 2026-12-19).

Test and build output goes to the logs route; JSON is minified; library frames in stack traces are
folded. Everything else in code stays byte-for-byte (tests/test_code_safety.py).
"""
import ast
import json
from pathlib import Path

import pytest

from app import code, code_shrink, logs, services

FIXTURES = Path(__file__).parent / "fixtures" / "code"


def load(name):
    return (FIXTURES / name).read_text()


def auto(text, level="medium", **kw):
    return services.compress_prompt(text, method="auto", level=level, **kw)


# --- JSON ---------------------------------------------------------------------------------------

def test_json_minify_keeps_the_exact_value():
    text = load("api_response.txt")
    out = auto(text)
    assert out["auto"]["route"] == "code"
    assert out["auto"]["code_shrunk"]["json_blocks"] == 1
    body = out["compressed"][out["compressed"].index("{"):]
    assert json.loads(body) == json.loads(text[text.index("{"):])
    assert out["tokens"]["gpt-4o"]["saved_pct"] >= 25


def test_json_minify_keeps_number_literals_and_duplicate_keys():
    src = '{\n  "price": 1.10,\n  "big": 12345678901234567890,\n  "a": 1,\n  "a": 2\n}'
    small = code_shrink.minify_json(src)
    assert small == '{"price":1.10,"big":12345678901234567890,"a":1,"a":2}'


def test_json_minify_keeps_spaces_inside_strings():
    src = '{\n  "msg": "a  b\\"  c",\n  "k": [ 1, 2 ]\n}'
    assert code_shrink.minify_json(src) == '{"msg":"a  b\\"  c","k":[1,2]}'


@pytest.mark.parametrize("src", [
    '{\n  // comment\n  "a": 1\n}',          # JSONC is not JSON
    '{\n  "a": 1,\n}',                        # trailing comma
    '{"a":1}',                                # already minified
    'not json at all',
])
def test_json_minify_leaves_anything_else_alone(src):
    assert code_shrink.minify_json(src) is None


def test_fenced_json_keeps_its_fence():
    text = load("package_json.txt")
    out = auto(text)
    assert "```json\n{" in out["compressed"] and out["compressed"].rstrip().endswith("}\n```")
    assert out["auto"]["code_shrunk"]["json_blocks"] == 1


def test_json_is_minified_at_light_too():
    assert auto(load("api_response.txt"), level="light")["auto"]["code_shrunk"]["json_blocks"] == 1


# --- Stack traces ---------------------------------------------------------------------------------

def frame_lines(text, needle):
    return [x for x in text.split("\n") if needle in x]


def test_python_trace_keeps_own_frames_errors_and_innermost():
    text = load("python_traceback.txt")
    out = auto(text)["compressed"]
    for line in frame_lines(text, '/app/shop/'):
        assert line in out
    assert "payments_sdk.errors.InvalidRequestError: No such price: 'None' (param: price)" in out
    assert 'payments_sdk/retry.py", line 58, in send' in out      # innermost
    assert 'payments_sdk/checkout.py", line 212' in out            # what our code called into
    assert "[6 library frames omitted: django]" in out
    assert "django/core/handlers" not in out


def test_trace_folding_does_not_warn_about_lost_numbers():
    out = auto(load("python_traceback.txt"))
    assert not [w for w in out["warnings"] if w["code"] == "risky_items_removed"]
    assert out["lost"] == []


def test_light_keeps_every_frame():
    text = load("python_traceback.txt")
    out = auto(text, level="light")
    assert out["auto"]["code_shrunk"]["frames_omitted"] == 0
    for line in frame_lines(text, 'File "'):
        assert line in out["compressed"]


def test_chained_python_trace_keeps_both_errors():
    out = auto(load("chained_traceback.txt"))["compressed"]
    assert "During handling of the above exception, another exception occurred:" in out
    assert "decimal.InvalidOperation" in out and "tools.errors.BadRow: row 1042" in out
    assert out.count('/app/tools/import_orders.py"') == 5


def test_node_stack_folds_framework_frames():
    text = load("node_stack.txt")
    out = auto(text)
    assert "at createUser (/app/src/lib/users.ts:27:31)" in out["compressed"]
    assert "at handler (/app/src/pages/api/auth/callback.ts:44:18)" in out["compressed"]
    assert "[11 library frames omitted: node, next]" in out["compressed"]
    assert out["tokens"]["gpt-4o"]["saved_pct"] >= 50


def test_java_stack_keeps_caused_by_and_more_line():
    text = load("java_stack.txt")
    out = auto(text)["compressed"]
    assert "Caused by: java.lang.NullPointerException" in out
    assert "\t... 15 more" in out
    for line in frame_lines(text, "com.acme."):
        assert line in out
    assert "org.springframework.web.servlet.DispatcherServlet" not in out


def test_frames_inside_a_protected_span_are_kept():
    text = load("node_stack.txt")
    start = text.index("    at process.")
    end = text.index("\n", text.index("router-server.js:377"))
    out = auto(text, protected_spans=[{"start": start, "end": end}])
    assert text[start:end] in out["compressed"]
    assert out["protected"] == {"total": 1, "intact": 1}


def test_a_single_library_frame_is_not_folded():
    text = ("Why?\n\nTraceback (most recent call last):\n"
            '  File "/app/main.py", line 3, in <module>\n    run()\n'
            '  File "/usr/lib/python3.12/json/__init__.py", line 346, in loads\n    return _default_decoder.decode(s)\n'
            "json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)\n")
    assert code_shrink.trace_edits(text) == []


# --- Test and build output -------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["pytest_output.txt", "jest_output.txt", "go_test_output.txt"])
def test_test_output_goes_to_the_logs_route_and_keeps_failures(name):
    text = load(name)
    assert logs.looks_like_tool_output(text)
    out = auto(text)
    assert out["auto"]["route"] == "logs"
    assert "test or build output" in out["auto"]["reason"]
    assert out["tokens"]["gpt-4o"]["saved_pct"] >= 15
    for line in text.split("\n"):
        if logs._FAILING.search(line) or line.startswith("E ") or "assert" in line:
            assert line in out["compressed"], line


def test_passing_test_named_after_an_error_is_routine():
    assert not logs.is_important("tests/test_auth.py::test_rejects_invalid_token PASSED   [ 40%]")
    assert logs.is_important("tests/test_auth.py::test_rejects_invalid_token FAILED   [ 40%]")


def test_source_code_with_tests_is_not_tool_output():
    src = "\n".join(f"def test_case_{i}():\n    assert add({i}, 1) == {i + 1}\n" for i in range(10))
    assert not logs.looks_like_tool_output(src)


# --- Code that must not change ---------------------------------------------------------------------

@pytest.mark.parametrize("level", ["light", "medium", "aggressive"])
def test_python_module_and_diff_stay_byte_identical(level):
    for name in ("python_module.txt", "diff.txt"):
        text = load(name)
        out = auto(text, level=level)
        for sp in code.find_code_spans(text):
            assert text[sp["start"]:sp["end"]] in out["compressed"]
    module = load("python_module.txt")
    body = module.split("```python\n")[1].split("```")[0]
    assert body in auto(module)["compressed"]
    ast.parse(body)


def test_every_fixture_comes_back_no_longer_and_spans_report_cleanly():
    for path in sorted(FIXTURES.glob("*.txt")):
        text = path.read_text()
        for level in ("light", "medium", "aggressive"):
            out = auto(text, level=level)
            assert len(out["compressed"]) <= len(text), path.name
            kinds = {s["kind"] for s in out["segments"]}
            assert kinds <= {"kept", "removed", "added"}
            rebuilt = "".join(s["text"] for s in out["segments"] if s["kind"] != "added")
            # the logs route's line diff ends every line with a newline, including the last one
            assert rebuilt.rstrip("\n") == text.rstrip("\n"), f"diff does not cover the original: {path.name} {level}"
