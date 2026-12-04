"""Read-only persistence helpers for committed benchmark result files."""

import json
import re

from . import benchmark


_RESULT_NAME = re.compile(r"^[A-Za-z0-9_.\-]+\.json$")


def list_results() -> list[dict]:
    items = []
    for path in sorted(benchmark.RESULTS_DIR.glob("*.json"), reverse=True):
        meta = json.loads(path.read_text()).get("meta", {})
        kind = "security" if path.name.startswith("security_") else "benchmark"
        items.append({"name": path.name, "kind": kind, "meta": meta})
    return items


def get_result(name: str) -> dict | None:
    path = benchmark.RESULTS_DIR / name
    if not _RESULT_NAME.match(name) or not path.is_file():
        return None
    return json.loads(path.read_text())
