"""Vercel installs the backend from pyproject.toml when it exists, so every package the hosted API
needs (requirements.txt) must be a main dependency there. A gap here took the hosted API down once."""
import re
import tomllib
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def _names(lines):
    return {re.split(r"[\[<>=!~ ]", line.strip(), maxsplit=1)[0].lower().replace("_", "-")
            for line in lines if line.strip() and not line.strip().startswith("#")}


def test_pyproject_main_dependencies_cover_requirements_txt():
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text())["project"]
    declared = _names(project["dependencies"])
    needed = _names((BACKEND / "requirements.txt").read_text().splitlines())
    assert needed <= declared, f"missing from pyproject.toml dependencies: {sorted(needed - declared)}"


def test_pypi_description_keeps_mcp_registry_ownership():
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text())["project"]
    description = (BACKEND / project["readme"]).read_text(encoding="utf-8")
    markers = [line for line in description.splitlines() if "mcp-name:" in line]
    assert markers == ["<!-- mcp-name: io.github.Aryan-Arora/toksnip -->"]
