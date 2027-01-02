"""Repetitive text costs about as much as ordinary text, and the limits and file rules hold."""
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import billing, compressor, file_reader, lint, log_sources, ml_service, services, weekly_email
from app.main import app

# These take a few seconds at most; the limit leaves room for a slow test machine.
SECONDS = 20
REPEATED = {
    "brackets": "def f():\n  return " + "(" * 60_000,
    "json": "[" * 60_000,
    "spaces": " " * 200_000 + "x",
    "full stops": "." * 200_000 + "x",
    "backticks": "`" * 200_000,
    "quotes": '"' * 200_000,
    "greeting": "cheers" + " " * 190_000 + "x",
    "same sentence": "Please note. " * 15_000,
    "numbered sentences": "".join(f"The cat {i} sat on mat number {i}. " for i in range(6000)),
    "abbreviations": "e.g. " * 40_000,
}


@pytest.mark.parametrize("name", REPEATED)
@pytest.mark.parametrize("method", ["auto", "query"])
def test_repeated_input_is_compressed_in_reasonable_time(name, method):
    text = REPEATED[name]
    start = time.perf_counter()
    result = services.compress_prompt(text, method=method, query="what is the cat number?" if method == "query" else "",
                                      tokenizer_ids=[])
    assert time.perf_counter() - start < SECONDS
    assert "".join(s["text"] for s in result["segments"] if s["kind"] != "added") == text
    assert "".join(s["text"] for s in result["segments"] if s["kind"] != "removed") == result["compressed"]


@pytest.mark.parametrize("name", ["full stops", "same sentence", "numbered sentences"])
def test_repeated_input_is_linted_in_reasonable_time(name):
    start = time.perf_counter()
    lint.lint(REPEATED[name])
    assert time.perf_counter() - start < SECONDS


def test_an_unchanged_long_text_is_not_shown_as_removed():
    text = " ".join(f"Point {i} says the river {'rose' if i % 2 else 'fell'} by {i} metres." for i in range(900))
    result = compressor.compress(text + " Please give the answer.")
    assert result["removed"] == ["Please give"]


def test_diff_still_rebuilds_both_texts_when_the_work_limit_is_reached(monkeypatch):
    monkeypatch.setattr(compressor, "_DIFF_PAIRS", 1000)
    old = "the cat sat on a mat. " * 400
    new = old.replace("cat", "dog", 50)
    segments = compressor._diff_segments(old, new)
    assert "".join(s["text"] for s in segments if s["kind"] != "added") == old
    assert "".join(s["text"] for s in segments if s["kind"] != "removed") == new


@pytest.mark.parametrize("path", [
    ".claude/.credentials.json", ".git-credentials", ".config/gcloud/application_default_credentials.json",
    ".codex/auth.json", ".config/gh/hosts.yml", ".claude.json", ".bash_history", ".zsh_history", ".azure/token.json"])
def test_sign_in_files_are_not_read(tmp_path, monkeypatch, path):
    monkeypatch.setenv("TOKSNIP_ALLOWED_DIRS", str(tmp_path))
    file = tmp_path / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("token")
    with pytest.raises(file_reader.FileRefused, match="secret"):
        file_reader.resolve(str(file))


@pytest.mark.parametrize("path", ["history.md", "auth.json", "hosts.yml", "CHANGELOG.md"])
def test_ordinary_files_with_similar_names_are_still_read(tmp_path, monkeypatch, path):
    monkeypatch.setenv("TOKSNIP_ALLOWED_DIRS", str(tmp_path))
    (tmp_path / path).write_text("hello")
    assert file_reader.resolve(str(tmp_path / path)).name == path


def test_log_receiver_does_not_answer_websites():
    receiver = log_sources.OtlpReceiver()
    receiver.lines.append("private line")
    server = ThreadingHTTPServer(("127.0.0.1", 0), receiver.handler(lambda text, level: text))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        for path, headers in (("/raw", {"Host": "attacker.example"}), ("/clear", {"Sec-Fetch-Site": "cross-site"})):
            with pytest.raises(urllib.error.HTTPError) as refused:
                urllib.request.urlopen(urllib.request.Request(base + path, headers=headers), timeout=10)
            assert refused.value.code == 403
        assert urllib.request.urlopen(base + "/raw", timeout=10).read() == b"private line"
    finally:
        server.shutdown()
        server.server_close()


def test_odd_characters_in_a_secret_header_are_refused_not_an_error(monkeypatch):
    monkeypatch.setenv("CRON_SECRET", "s" * 32)
    monkeypatch.setenv("ML_TOKEN", "m" * 32)
    for check in (weekly_email.check_cron, ml_service._check):
        with pytest.raises(HTTPException) as refused:
            check("Bearer \u00e9")
        assert refused.value.status_code == 401
    with pytest.raises(billing.BadSignature):
        billing.verify_lemon(json.dumps({}).encode(), "\u00e9", "secret")


def test_feedback_has_its_own_smaller_allowance():
    client = TestClient(app)
    message = {"kind": "bug", "page": "home", "message": "hi"}
    codes = [client.post("/feedback", json=message).status_code for _ in range(6)]
    assert 429 not in codes[:5] and codes[5] == 429
    assert client.post("/lint", json={"text": "hi"}).status_code == 200
