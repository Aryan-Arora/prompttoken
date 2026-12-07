"""Read-only persistence helpers for committed benchmark result files."""

import json
import re

from . import benchmark


_RESULT_NAME = re.compile(r"^[A-Za-z0-9_.\-]+\.json$")


def result_kind(data: dict) -> str | None:
    """Which viewer can display a result file, judged by its shape; None if neither can.

    results/ also holds one-off experiments (E1b, E7, E8, improvement checks) whose layout the web
    tables do not understand. Those must not be listed, or selecting one would break the page.
    """
    meta, methods = data.get("meta"), data.get("methods")
    if not isinstance(meta, dict) or not isinstance(methods, dict) or not methods:
        return None
    rows = list(methods.values())
    if all(isinstance(r, dict) and "guardrails" in r and "injection" in r for r in rows):
        return "security"
    if meta.get("task") and all(isinstance(r, dict) and "score" in r and "tokens_saved_pct" in r for r in rows):
        return "benchmark" if set(methods) - {"original"} else None  # a baseline-only check has nothing to compare
    return None


def list_results() -> list[dict]:
    full, partial = [], []
    for path in sorted(benchmark.RESULTS_DIR.glob("*.json"), reverse=True):
        data = json.loads(path.read_text())
        kind = result_kind(data)
        if kind is None:
            continue
        # Runs limited to a few methods go after complete ones, so the page opens on a full run.
        target = partial if "_subset-" in path.name else full
        target.append({"name": path.name, "kind": kind, "meta": data["meta"]})
    return full + partial


def get_result(name: str) -> dict | None:
    path = benchmark.RESULTS_DIR / name
    if not _RESULT_NAME.match(name) or not path.is_file():
        return None
    return json.loads(path.read_text())
