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


def test_both_install_layouts_expose_package_name_and_legacy_command():
    import runpy

    build = runpy.run_path(str(BACKEND.parent / "packaging" / "pypi" / "build.py"))
    checkout = tomllib.loads((BACKEND / "pyproject.toml").read_text())["project"]
    wheel = tomllib.loads(build["PYPROJECT"].format(version=build["version"]()))["project"]
    assert wheel["version"] == checkout["version"]
    for project in (checkout, wheel):
        scripts = project["scripts"]
        assert scripts[project["name"]] == scripts["toksnip-mcp"]


def test_mcp_handshake_reports_checkout_version():
    import asyncio
    from mcp import Client
    from app.mcp_server import mcp

    async def check():
        async with Client(mcp) as client:
            expected = tomllib.loads((BACKEND / "pyproject.toml").read_text())["project"]["version"]
            assert client.server_info.version == expected

    asyncio.run(check())
