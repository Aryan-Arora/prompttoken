"""The logs people paste first: recognised as logs, and checked line by line that no error was lost."""
import json

import pytest

from app import logs, services

BAD = (60, 130)
STAMP = [f"10:{i // 60:02d}:{i % 60:02d}" for i in range(150)]


def message(i):
    return "upstream timeout provider=paygate" if i in BAD else f"GET /v1/orders 200 in {40 + i % 9}ms user=u{1200 + i % 17}"


def level(i):
    return "error" if i in BAD else "info"


SOURCES = {
    "nginx": lambda i: f'10.0.0.{i % 5} - - [20/Dec/2026:{STAMP[i]} +0000] "GET /v1/orders HTTP/1.1" '
                       f'{502 if i in BAD else 200} {900 + i % 50} "-" "curl/8"',
    "kubernetes": lambda i: f"{'E' if i in BAD else 'I'}1220 {STAMP[i]}.123456       1 controller.go:{100 + i % 4}] {message(i)}",
    "datadog json": lambda i: json.dumps({"status": level(i), "service": "api", "message": message(i), "ts": 1797000000 + i}),
    "logfmt without a time": lambda i: f'level={level(i)} msg="{message(i)}"',
    "pino": lambda i: json.dumps({"level": 50 if i in BAD else 30, "time": 1797000000 + i, "msg": f"job {i} ended"}),
    "requests without a time": message,
}


@pytest.mark.parametrize("name", SOURCES)
def test_common_logs_are_recognised_and_keep_every_error(name):
    lines = [SOURCES[name](i) for i in range(150)]
    result = services.compress_prompt("\n".join(lines), tokenizer_ids=["gpt-4o"], method="auto")
    assert result["auto"]["route"] == "logs"
    assert result["tokens"]["gpt-4o"]["saved_pct"] > 60
    for i in BAD:
        assert any(logs.message_key(x) == logs.message_key(lines[i]) for x in result["compressed"].split("\n"))
    check = result["error_check"]
    assert check["found"] == check["kept"] >= 1


def test_server_errors_survive_even_when_they_are_common():
    lines = [f"GET /v1/orders/{i} {(200, 500, 404)[i % 3]} in 5ms" for i in range(90)]
    small = logs.compact("\n".join(lines), "medium").split("\n")
    assert all(x in small for x in lines if " 500 " in x)
    assert any(" 404 " in x for x in small)


@pytest.mark.parametrize("text", [
    "\n".join(f"- GET /v1/things/{i} returns 200 with a list of things." for i in range(12)),
    "\n".join(f"service{i}:\n  image: x\n  logging:\n    level: info" for i in range(20)),
    "id,status,total\n" + "\n".join(f"{i},error,{i * 3}" for i in range(50)),
    "[\n" + ",\n".join(f'  {{"id": {i}, "status": "error", "total": {i * 37}}}' for i in range(50)) + "\n]",
])
def test_data_config_and_docs_are_not_logs(text):
    assert not logs.looks_like_log(text)


def test_error_check_counts_the_two_texts():
    original = "INFO ok\nERROR one failed\nERROR two failed\n    at com.example.Pay.run(Pay.java:10)"
    assert logs.error_check(original, original) == {"found": 2, "kept": 2}
    assert logs.error_check(original, "INFO ok\nERROR one failed") == {"found": 2, "kept": 1}


def test_a_question_typed_under_a_log_is_kept_and_reported():
    text = "\n".join(SOURCES["nginx"](i) for i in range(150)) + "\n\nWhy did the payments fail?"
    result = services.compress_prompt(text, tokenizer_ids=["gpt-4o"], method="auto", level="aggressive")
    assert result["auto"]["question"]["text"] == "Why did the payments fail?"
    assert result["compressed"].rstrip().endswith("Why did the payments fail?")
    assert result["error_check"] == {"found": 2, "kept": 2}  # the question says "fail" but is not an error
    assert result["protected"] == {"total": 0, "intact": 0}  # the caller locked nothing


def test_prose_replies_carry_no_error_check():
    assert "error_check" not in services.compress_prompt("Please fix the error.", tokenizer_ids=["gpt-4o"], method="auto")
