from app import logs


def stamp(i, message):
    return f"2026-12-07 10:00:{i:02d}.123 {message}"


def test_exact_repeats_collapse_and_count():
    text = "\n".join(stamp(i, "INFO heartbeat ok") for i in range(20))
    out = logs.compact(text, "light")
    assert "repeated 19 more times" in out and len(out.splitlines()) == 2


def test_error_with_a_different_code_is_never_merged():
    text = "\n".join([stamp(1, "ERROR request failed status=500"), stamp(2, "ERROR request failed status=503")] * 5)
    for level in logs.LEVELS:
        out = logs.compact(text, level)
        assert "status=500" in out and "status=503" in out
        assert logs.missing_messages(text, out) == []


def test_similar_routine_lines_keep_first_and_last():
    text = "\n".join(stamp(i, f"INFO processed item {i}") for i in range(30))
    out = logs.compact(text, "medium")
    assert "item 0" in out and "item 29" in out and "similar 29 more times" in out
    assert logs.compact(text, "light") == text


def test_repeated_traceback_block_collapses():
    block = ['Traceback (most recent call last):', '  File "app.py", line 10, in run', '    go()',
             'ValueError: bad input']
    text = "\n".join(block * 6)
    out = logs.compact(text, "light")
    assert out.count("ValueError: bad input") == 1 and "4-line block repeated 5 more times" in out


def test_aggressive_thins_interleaved_routine_lines_but_keeps_errors():
    lines = []
    for i in range(20):
        lines += [stamp(i, f"INFO get /a {i}"), stamp(i, f"DEBUG cache miss {i}")]
    lines.insert(25, stamp(30, "ERROR disk full on /var"))
    text = "\n".join(lines)
    out = logs.compact(text, "aggressive")
    assert "ERROR disk full on /var" in out and "routine lines omitted" in out
    assert len(out) < len(text) / 3


def test_short_or_unrepetitive_text_is_returned_unchanged():
    text = "one line\nanother line\n"
    assert logs.compact(text, "aggressive") == text
