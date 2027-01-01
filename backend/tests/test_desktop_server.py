"""The desktop app's local server only answers the app's own window.

desktop/server.py adds middleware and routes to the shared FastAPI app, so it runs in a
subprocess. Importing it here would change app.main for every other test.
"""

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"
DESKTOP = REPO / "desktop"
PORT = 8765
KEY = secrets.token_hex(16)  # a new one per run, as the app does

PROBE = r"""
import json
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

import server

port, key, web_dir, data_dir = int(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
app = server.create_app(web_dir, data_dir, port, key)
base = f"http://127.0.0.1:{port}"
cookie = f"{server.SESSION_COOKIE}={key}"


def client():
    return TestClient(app, base_url=base)


def status(path, headers=None):
    return client().get(path, headers=headers or {}).status_code


result = {}

launch = client().get("/", headers={"x-toksnip-launch": key})
result["launch_status"] = launch.status_code
result["launch_cookie"] = launch.headers.get("set-cookie", "")

result["launch_header_on_other_page"] = status("/analyze", {"x-toksnip-launch": key})
result["no_cookie"] = status("/")
result["wrong_launch_key"] = status("/", {"x-toksnip-launch": "not-the-key"})
result["wrong_cookie"] = status("/analyze", {"cookie": f"{server.SESSION_COOKIE}=not-the-key"})
result["wrong_host"] = status("/", {"cookie": cookie, "host": "evil.example"})
result["foreign_origin"] = status("/", {"cookie": cookie, "origin": "https://evil.example"})
result["cross_site_fetch"] = status("/", {"cookie": cookie, "sec-fetch-site": "cross-site"})
result["own_origin"] = status("/", {"cookie": cookie, "origin": base})

pages = {}
for page in server.PAGES:
    response = client().get(page, headers={"cookie": cookie})
    pages[page] = {"status": response.status_code, "body": response.text}
result["pages"] = pages
compress = client().post(
    "/compress", json={"text": "Please could you kindly tidy this sentence.", "method": "rules"},
    headers={"cookie": cookie},
)
result["compress_post"] = {"status": compress.status_code, "body": compress.text}

print(json.dumps(result))
"""


@pytest.fixture(scope="module")
def probe(tmp_path_factory):
    root = tmp_path_factory.mktemp("desktop")
    web = root / "web"
    web.mkdir()
    (web / "index.html").write_text("<!doctype html><title>Toksnip desktop test</title>")
    data = root / "data"

    env = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join([str(BACKEND), str(DESKTOP)]),
        PYTHONDONTWRITEBYTECODE="1",
    )
    completed = subprocess.run(
        [sys.executable, "-c", PROBE, str(PORT), KEY, str(web), str(data)],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout.strip().splitlines()[-1]), web


def test_launch_header_on_the_root_page_sets_the_session_cookie(probe):
    result, _ = probe

    assert result["launch_status"] == 200
    cookie = result["launch_cookie"]
    assert f"toksnip_session={KEY}" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie


def test_launch_header_does_not_work_on_other_pages(probe):
    result, _ = probe

    assert result["launch_header_on_other_page"] == 403


def test_requests_without_a_valid_session_are_refused(probe):
    result, _ = probe

    assert result["no_cookie"] == 403
    assert result["wrong_launch_key"] == 403
    assert result["wrong_cookie"] == 403


def test_wrong_host_is_refused_even_with_the_session(probe):
    result, _ = probe

    assert result["wrong_host"] == 403


def test_foreign_origin_is_refused_even_with_the_session(probe):
    result, _ = probe

    assert result["foreign_origin"] == 403
    assert result["cross_site_fetch"] == 403


def test_the_app_own_origin_is_allowed(probe):
    result, _ = probe

    assert result["own_origin"] == 200


def test_every_public_page_route_returns_index_html(probe):
    result, web = probe
    index = (web / "index.html").read_text()
    pages = {page: response for page, response in result["pages"].items() if page != "/docs"}

    assert pages, "no page routes were probed"
    for page, response in pages.items():
        assert response["status"] == 200, page
        assert response["body"] == index, page


def test_desktop_docs_page_returns_index_html(probe):
    result, web = probe

    assert result["pages"]["/docs"]["body"] == (web / "index.html").read_text()


def test_compress_api_still_answers_post_on_the_page_path(probe):
    result, _ = probe

    assert result["compress_post"]["status"] == 200
    assert '"compressed"' in result["compress_post"]["body"]
