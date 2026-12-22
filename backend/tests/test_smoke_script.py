"""Run the production smoke checks against this checkout, so a broken check or a regression shows up
before the deploy rather than after it."""
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import code, services
from app.main import app

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "smoke_prod.py"


@pytest.fixture
def smoke(monkeypatch):
    monkeypatch.setattr("sys.argv", ["smoke_prod.py"])
    spec = importlib.util.spec_from_file_location("smoke_prod", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    client = TestClient(app)

    def call(method, path, body=None, headers=None, expect=200):
        if not path.startswith("/api/"):
            return '<div id="root"></div>'  # website pages are not served by the API
        reply = client.request(method, path.removeprefix("/api"), json=body, headers=headers)
        if reply.status_code != expect:
            module.failures.append(f"{method} {path}: status {reply.status_code}")
            return None
        return reply.json() if reply.content else {}

    monkeypatch.setattr(module, "call", call)
    return module


def test_smoke_checks_pass_on_this_checkout(smoke, capsys):
    assert smoke.main() == 0, capsys.readouterr().out


def test_smoke_checks_notice_a_changed_protected_span(smoke, monkeypatch):
    real = services.compress_prompt

    def broken(**kwargs):
        out = real(**kwargs)
        return {**out, "protected": {**out["protected"], "intact": out["protected"]["total"] - 1}}

    monkeypatch.setattr(services, "compress_prompt", broken)
    assert smoke.main() == 1


def test_smoke_checks_notice_cut_code(smoke, monkeypatch):
    monkeypatch.setattr(code, "find_code_spans", lambda text: [])
    assert smoke.main() == 1
