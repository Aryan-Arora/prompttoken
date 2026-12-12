from fastapi.testclient import TestClient

from app import logs, mcp_server, services
from app.main import app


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
    assert "item 0" in out and "item 29" in out and "[28 similar lines omitted]" in out
    light = logs.compact(text, "light")
    assert "item 0" in light and "item 29" in light and "[28 similar lines omitted]" in light


def test_light_keeps_values_that_do_not_repeat_back_to_back():
    kinds = "ABACBBACABCCABAC"  # no line shape repeats back to back often enough to collapse
    words = {"A": "processed item", "B": "cache size", "C": "queue depth"}
    text = "\n".join(stamp(i, f"INFO {words[k]} {i}") for i, k in enumerate(kinds))
    assert logs.compact(text, "light") == text


def test_repeated_traceback_block_collapses():
    block = ['Traceback (most recent call last):', '  File "app.py", line 10, in run', '    go()',
             'ValueError: bad input']
    text = "\n".join(block * 6)
    out = logs.compact(text, "light")
    assert out.count("ValueError: bad input") == 1 and "last 4 lines repeated 5 more times" in out


def test_aggressive_thins_interleaved_routine_lines_but_keeps_errors():
    lines = []
    for i in range(20):
        lines += [stamp(i, f"INFO get /a {i}"), stamp(i, f"DEBUG cache miss {i}")]
    lines.insert(25, stamp(30, "ERROR disk full on /var"))
    text = "\n".join(lines)
    out = logs.compact(text, "aggressive")
    assert "ERROR disk full on /var" in out and "lines omitted]" in out
    assert len(out) < len(text) / 2  # half, because three lines each side of the error are kept
    assert all(near in out for near in lines[22:29])


def test_short_or_unrepetitive_text_is_returned_unchanged():
    text = "one line\nanother line\n"
    assert logs.compact(text, "aggressive") == text


LOG = "\n".join([stamp(i, f"INFO request {i} served") for i in range(40)]
                + [stamp(41, "ERROR database refused connection code=53300")]
                + [stamp(i, "INFO heartbeat ok") for i in range(42, 60)]) + "\n"


def test_auto_routes_logs_and_reports_no_lost_errors():
    out = services.compress_prompt(LOG, method="auto", tokenizer_ids=["gpt-4o"])
    assert out["auto"]["route"] == "logs" and out["lost"] == []
    assert "code=53300" in out["compressed"] and out["tokens"]["gpt-4o"]["saved_pct"] > 50
    # the diff accounts for every original line
    assert "".join(s["text"] for s in out["segments"] if s["kind"] != "added").rstrip("\n") == LOG.rstrip("\n")


def test_protected_log_line_survives_every_level():
    wanted = "INFO request 20 served"
    start = LOG.index(wanted)
    for level in logs.LEVELS:
        out = services.compress_prompt(LOG, method="logs", level=level, tokenizer_ids=["gpt-4o"],
                                       protected_spans=[{"start": start, "end": start + len(wanted)}])
        assert wanted in out["compressed"] and out["protected"] == {"total": 1, "intact": 1}


def test_ordinary_text_is_not_mistaken_for_a_log():
    prose = "\n".join(["Please plan a trip to Japan.", "Include museums and food.", "Keep it under budget.",
                       "We arrive on Monday.", "We leave on Friday.", "No long train rides.",
                       "Add a rainy day plan.", "Thank you."])
    assert not logs.looks_like_log(prose)


def test_http_and_mcp_accept_logs():
    reply = TestClient(app).post("/compress", json={"text": LOG, "method": "logs", "tokenizers": ["gpt-4o"]})
    assert reply.status_code == 200
    assert mcp_server.compress_prompt(LOG, method="logs").tokens["gpt-4o"]["saved"] > 0


def test_medium_handles_mixed_lines_and_keeps_context_before_an_error():
    lines = [stamp(i % 60, f"INFO {('GET /a', 'cache miss', 'job done')[i % 3]} {i}ms") for i in range(90)]
    lines.insert(60, stamp(5, "ERROR upstream timeout"))
    text = "\n".join(lines)
    out = logs.compact(text, "medium")
    assert len(out) < len(text) / 3
    for near in lines[57:64]:
        assert near in out


def test_common_log_formats_are_recognised():
    for line in ("Jun 14 15:16:01 host sshd(pam_unix)[19939]: authentication failure",
                 "[Sun Dec 04 04:47:44 2005] [notice] workerEnv.init() ok",
                 "svc.log.1.2017-05-16_13:53:08 2017-05-16 00:00:00.008 25746 INFO api request",
                 "17/06/09 20:10:40 INFO executor.Executor: Finished task",
                 "- 1117838570 2005.06.03 R02-M1 2005-06-03-15.42.50.363779 RAS KERNEL INFO parity error"):
        assert logs.looks_like_log("\n".join([line] * 10)), line


def _routine(n, slow_at=None, status_at=None):
    rows = []
    for i in range(n):
        took = 40000 if i == slow_at else 30 + i % 50
        status = 503 if i == status_at else 200
        rows.append(f"2026-12-08 10:00:{i % 60:02d} INFO served path=/api/items status={status} duration_ms={took}")
    return rows


def test_a_slow_request_among_fast_ones_is_kept():
    from app import logs

    lines = _routine(60, slow_at=33)
    for level in ("medium", "aggressive"):
        assert lines[33] in logs.compact("\n".join(lines), level).split("\n")


def test_a_rare_status_is_kept():
    from app import logs

    lines = _routine(60, status_at=21)
    assert lines[21] in logs.compact("\n".join(lines), "medium").split("\n")


def test_ids_and_counters_are_not_treated_as_unusual():
    from app import logs

    lines = [f"2026-12-08 10:00:00 INFO stored block id={i * 37} bytes={1000 + i}" for i in range(200)]
    assert logs.unusual_lines(lines) == set()
