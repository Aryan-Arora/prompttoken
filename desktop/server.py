"""Run the existing Toksnip API and built frontend inside the macOS app."""

import argparse
import os
from pathlib import Path
import secrets
import shutil
import socket
import tempfile
import threading
import time

from fastapi import Request
from fastapi.responses import FileResponse, PlainTextResponse
from starlette.staticfiles import StaticFiles
import uvicorn


HOST = "127.0.0.1"
SESSION_COOKIE = "toksnip_session"
PAGES = (
    "/", "/analyze", "/compress", "/benchmark", "/benchmarks",
    "/docs", "/support", "/privacy", "/terms", "/refunds", "/shipping", "/contact",
)
BUNDLED_DATA = Path(__file__).resolve().parent


def seed_files(source: Path, destination: Path, pattern: str) -> None:
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    for bundled in source.glob(pattern):
        target = destination / bundled.name
        if not bundled.is_file() or target.exists():
            continue
        # Publish a complete file once, even if two app instances start together.
        with tempfile.NamedTemporaryFile(dir=destination) as temporary:
            shutil.copyfile(bundled, temporary.name)
            try:
                os.link(temporary.name, target)
            except FileExistsError:
                pass


def create_app(web_dir: Path, data_dir: Path, port: int, key: str):
    results = data_dir / "results"
    seed_files(BUNDLED_DATA / "results", results, "*.json")
    token_cache = data_dir / "tiktoken-cache"
    seed_files(BUNDLED_DATA / "tiktoken-cache", token_cache, "*")
    os.environ["TIKTOKEN_CACHE_DIR"] = str(token_cache)
    os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

    from app import benchmark
    from app.main import app

    benchmark.RESULTS_DIR = results
    authority = f"{HOST}:{port}"
    origin = f"http://{authority}"
    key_bytes = key.encode()

    @app.middleware("http")
    async def desktop_session(request: Request, call_next):
        headers = request.headers
        if (
            headers.get("host") != authority
            or headers.get("origin") not in (None, origin)
            or headers.get("sec-fetch-site") not in (None, "none", "same-origin")
        ):
            return PlainTextResponse("Forbidden", status_code=403)

        is_launch = (
            request.method == "GET"
            and request.url.path == "/"
            and secrets.compare_digest(headers.get("x-toksnip-launch", "").encode(), key_bytes)
        )
        session = request.cookies.get(SESSION_COOKIE, "")
        if not is_launch and not secrets.compare_digest(session.encode(), key_bytes):
            return PlainTextResponse("Forbidden", status_code=403)

        response = await call_next(request)
        if is_launch:
            response.set_cookie(SESSION_COOKIE, key, httponly=True, samesite="strict")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        return response

    def index():
        return FileResponse(web_dir / "index.html", headers={"Cache-Control": "no-cache"})

    for page in PAGES:
        app.add_api_route(page, index, methods=["GET", "HEAD"], include_in_schema=False)
    app.mount("/", StaticFiles(directory=web_dir), name="desktop-assets")
    return app


class DesktopServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            print(f"TOKSNIP_PORT={self.config.port}", flush=True)


def watch_parent(pid: int) -> None:
    while os.getppid() == pid:
        time.sleep(1)
    os._exit(0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-dir", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--parent-pid", type=int)
    args = parser.parse_args()
    key = os.environ.pop("TOKSNIP_DESKTOP_KEY", "")
    if not key:
        parser.error("TOKSNIP_DESKTOP_KEY is required")
    if not (args.web_dir / "index.html").is_file():
        parser.error("the bundled web build is missing")
    if args.parent_pid:
        threading.Thread(target=watch_parent, args=(args.parent_pid,), daemon=True).start()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((HOST, 0))
        port = listener.getsockname()[1]
        app = create_app(args.web_dir, args.data_dir, port, key)
        config = uvicorn.Config(
            app, host=HOST, port=port, access_log=False, proxy_headers=False,
            timeout_graceful_shutdown=2, log_level="warning",
        )
        DesktopServer(config).run(sockets=[listener])


if __name__ == "__main__":
    main()
