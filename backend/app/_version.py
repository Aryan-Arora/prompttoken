"""Shared version for MCP initialization and API receipts, without importing API dependencies."""

import tomllib
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


@lru_cache(maxsize=1)
def engine_version() -> str:
    # A checkout may be on a newer revision than a globally installed wheel.
    project_file = Path(__file__).resolve().parents[1] / "pyproject.toml"
    if project_file.parent.name == "backend" and project_file.is_file():
        project = tomllib.loads(project_file.read_text(encoding="utf-8")).get("project", {})
        if project.get("name") == "toksnip" and project.get("version"):
            return project["version"]
    try:
        return version("toksnip")
    except PackageNotFoundError:
        return "unknown"
