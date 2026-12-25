"""Build the `toksnip` package for PyPI: the MCP server, local compression and token counting, with
the default tokenizers' vocabularies inside so it works offline from the first run.

    python packaging/pypi/build.py            # wheel and sdist in packaging/pypi/dist
    python packaging/pypi/build.py --no-vocab # skip bundling (no network needed)

The repository keeps the code in backend/app (the web API and Vercel use that layout). The published
package is called `toksnip`, so this script copies backend/app to a staging folder as `toksnip`,
bundles the vocabularies there, writes the package metadata and runs `python -m build`. All imports
inside the package are relative, so the rename needs no code changes.
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BACKEND = ROOT / "backend"
STAGE = HERE / "build" / "stage"
DIST = HERE / "dist"

# Research and benchmark scripts stay in the repository: they need datasets and large models.
RESEARCH = {
    "aggregate_seeds", "frontier_eval", "improved_eval", "logs_debug", "logs_eval", "logs_outliers",
    "mcp_savings", "ml_service", "prose_auto_check", "prose_eval", "quality_judge", "question_overlap", "ranker_confirm",
    "ranker_dev", "tiny_prose_train",
}


def version():
    text = (BACKEND / "pyproject.toml").read_text()
    return re.search(r'^version = "([^"]+)"', text, re.M).group(1)


def stage(bundle_vocab):
    if STAGE.exists():
        shutil.rmtree(STAGE)
    package = STAGE / "toksnip"
    shutil.copytree(BACKEND / "app", package,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "vocab", *(f"{m}.py" for m in RESEARCH)))
    leftover = [p.name for p in package.glob("*.py")
                if re.search(r"^from \. import .*\b(" + "|".join(RESEARCH) + r")\b", p.read_text(), re.M)]
    if leftover:
        sys.exit(f"these modules import research scripts left out of the package: {leftover}")
    if bundle_vocab:
        subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, sys.argv[1]); "
                        "from toksnip import prefetch; prefetch.bundle(dest=sys.argv[2])",
                        str(STAGE), str(package / "vocab")], check=True)
        (package / "vocab" / "NOTICE.txt").write_text(VOCAB_NOTICE)
    shutil.copy(BACKEND / "README-package.md", STAGE / "README.md")
    shutil.copy(ROOT / "LICENSE", STAGE / "LICENSE")
    (STAGE / "pyproject.toml").write_text(PYPROJECT.format(version=version()))
    (STAGE / "MANIFEST.in").write_text("recursive-include toksnip/vocab *\nrecursive-include toksnip/models *.npz\n")


def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    subprocess.run([sys.executable, "-m", "build", "--outdir", str(DIST), str(STAGE)], check=True)
    print("\n".join(str(p) for p in sorted(DIST.iterdir())))


VOCAB_NOTICE = """Tokenizer vocabularies bundled so token counting works offline.

tiktoken/  OpenAI's o200k_base and cl100k_base files, as published for the tiktoken library
           (https://github.com/openai/tiktoken, MIT licence). tiktoken checks their SHA-256.
hf/TinyLlama--TinyLlama-1.1B-Chat-v1.0/  the TinyLlama tokenizer files
           (https://huggingface.co/TinyLlama/TinyLlama-1.1B-Chat-v1.0, Apache 2.0). No model weights.
"""

PYPROJECT = """[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "toksnip"
version = "{version}"
description = "Shorten the text you send to AI models: MCP server, local compression and offline token counting"
readme = "README.md"
requires-python = ">=3.11"
license = "Apache-2.0"
license-files = ["LICENSE"]
keywords = ["llm", "mcp", "prompt-compression", "tokens", "tiktoken"]
classifiers = [
    "Development Status :: 4 - Beta",
    "Intended Audience :: Developers",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Operating System :: OS Independent",
    "Topic :: Software Development :: Libraries",
]
dependencies = [
    "mcp>=2.0.0,<3.0.0",
    "tiktoken>=0.14.0",
    "transformers>=5.24.1",
    "pydantic>=2.9.2",
    "pypdf>=6.0.0",
    "tree-sitter>=0.25.0",
    "tree-sitter-typescript>=0.23.2",
]

[project.optional-dependencies]
api = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.55.0",
    "psycopg[binary]>=3.2.3",
    "PyJWT[crypto]>=2.15.1",
    "python-dotenv>=1.2.4",
]

[project.urls]
Homepage = "https://toksnip.com"
Source = "https://github.com/Aryan-Arora/prompttoken"
Documentation = "https://github.com/Aryan-Arora/prompttoken/blob/main/docs/mcp.md"
Issues = "https://github.com/Aryan-Arora/prompttoken/issues"

[project.scripts]
toksnip = "toksnip.cli:main"
toksnip-mcp = "toksnip.cli:main"
toksnip-prefetch = "toksnip.prefetch:cli"
toksnip-logs = "toksnip.log_sources:cli"

[tool.setuptools.packages.find]
include = ["toksnip*"]

[tool.setuptools.package-data]
toksnip = ["vocab/**/*", "vocab/*", "models/*.npz"]
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-vocab", action="store_true")
    args = ap.parse_args()
    stage(not args.no_vocab)
    build()
