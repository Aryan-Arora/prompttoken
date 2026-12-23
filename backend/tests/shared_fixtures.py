"""One set of cases for both transports (checklist M4): tests/fixtures/shared/cases.json.

test_shared_http.py sends every case to FastAPI and test_shared_mcp.py sends the same cases to the MCP
server. Both compare the reply with the same recorded answer, so neither can drift from the other.

After an intended change to compression, re-record and review the diff:

    cd backend && python -m tests.shared_fixtures
"""
import json
from pathlib import Path

PATH = Path(__file__).parent / "fixtures" / "shared" / "cases.json"
VOLATILE = {"latency_ms"}
MCP_ONLY = {"approval"}


def cases(kind):
    return [c for c in json.loads(PATH.read_text(encoding="utf-8")) if c["kind"] == kind]


def ids(items):
    return [c["name"] for c in items]


def comparable(reply):
    """A compression reply without timing, the MCP consent block and fields that are not set."""
    return {k: v for k, v in reply.items() if k not in VOLATILE | MCP_ONLY and v is not None}


def _record():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    items = json.loads(PATH.read_text(encoding="utf-8"))
    for case in items:
        if case["kind"] == "compress":
            reply = client.post("/compress", json=case["request"])
            reply.raise_for_status()
            case["expected"] = comparable(reply.json())
        elif case["kind"] == "analyze":
            case["expected"] = {
                "results": client.post("/tokenize", json=case["request"]).json()["results"],
                "lint": client.post("/lint", json={"text": case["request"]["text"]}).json()}
    PATH.write_text(json.dumps(items, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    _record()
