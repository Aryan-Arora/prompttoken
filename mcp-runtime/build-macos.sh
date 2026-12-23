#!/bin/bash
set -euo pipefail

runtime_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
repo_dir="$(cd -- "$runtime_dir/.." && pwd -P)"
build_dir="$runtime_dir/.build"
dist_dir="$runtime_dir/dist"
package_name="Toksnip-MCP-macos-arm64"
final_package="$dist_dir/$package_name"
final_archive="$dist_dir/$package_name.tar.gz"
python_version="${TOKSNIP_PYTHON_VERSION:-3.13.5}"

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

[[ "$(uname -s):$(uname -m)" == Darwin:arm64 ]] || fail "Build on an Apple Silicon Mac."
[[ "$python_version" == 3.13.* ]] || fail "TOKSNIP_PYTHON_VERSION must select CPython 3.13."
for tool in uv tar shasum; do
    command -v "$tool" >/dev/null || fail "Install $tool to build the MCP runtime."
done
for source in \
    backend/pyproject.toml \
    backend/requirements-mcp-runtime.txt \
    backend/app/mcp_server.py \
    plugin/toksnip/plugin.json \
    plugin/toksnip/mcp.json \
    mcp-runtime/install.sh \
    mcp-runtime/README.md; do
    [[ -e "$repo_dir/$source" ]] || fail "Missing $source."
done

mkdir -p -- "$build_dir" "$dist_dir"
staging="$(mktemp -d "$build_dir/package.XXXXXX")"
stage_package="$staging/$package_name"
python_bundle="$stage_package/runtime/python"

finish() {
    status=$?
    if [[ $status -eq 0 ]]; then
        rm -rf -- "$staging"
    else
        printf 'The incomplete package is in %s\n' "$staging" >&2
    fi
    exit "$status"
}
trap finish EXIT

mkdir -p -- \
    "$stage_package/bin" \
    "$stage_package/backend/app" \
    "$stage_package/runtime" \
    "$stage_package/share" \
    "$stage_package/tiktoken-cache" \
    "$stage_package/hf-cache"

printf '\nBundling CPython %s\n' "$python_version"
export UV_PYTHON_INSTALL_DIR="$build_dir/python-runtime"
uv python install --no-config --no-bin "$python_version"
managed_python="$(uv python find --no-config --no-project --managed-python "$python_version")"
managed_root="$(cd -- "$(dirname -- "$managed_python")/.." && pwd -P)"
/usr/bin/ditto --norsrc "$managed_root" "$python_bundle"

bundled_python="$python_bundle/bin/python3.13"
site_packages="$("$bundled_python" -BEs -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
case "$site_packages" in
    "$python_bundle/"*) ;;
    *) fail "CPython resolved its package directory outside the runtime bundle." ;;
esac

printf '\nInstalling MCP runtime dependencies\n'
MACOSX_DEPLOYMENT_TARGET=14.0 uv pip install --no-config --python "$bundled_python" \
    --target "$site_packages" --link-mode copy \
    -r "$repo_dir/backend/requirements-mcp-runtime.txt"

/usr/bin/install -m 0644 "$repo_dir/backend/pyproject.toml" "$stage_package/backend/"
/usr/bin/install -m 0644 "$repo_dir"/backend/app/*.py "$stage_package/backend/app/"
/usr/bin/install -m 0755 "$repo_dir/mcp-runtime/install.sh" "$stage_package/install.sh"
/usr/bin/install -m 0644 "$repo_dir/mcp-runtime/README.md" "$stage_package/README.md"
/usr/bin/ditto --norsrc "$repo_dir/plugin/toksnip" "$stage_package/share/toksnip"

printf '%s\n' \
    '#!/bin/bash' \
    'set -euo pipefail' \
    'script_path="$0"' \
    'while [[ -L "$script_path" ]]; do' \
    '    script_dir="$(cd -- "$(dirname -- "$script_path")" && pwd -P)"' \
    '    link_target="$(readlink "$script_path")"' \
    '    if [[ "$link_target" == /* ]]; then' \
    '        script_path="$link_target"' \
    '    else' \
    '        script_path="$script_dir/$link_target"' \
    '    fi' \
    'done' \
    'bundle_dir="$(cd -- "$(dirname -- "$script_path")/.." && pwd -P)"' \
    'export TIKTOKEN_CACHE_DIR="$bundle_dir/tiktoken-cache"' \
    'export HF_HOME="$bundle_dir/hf-cache"' \
    'export PYTHONNOUSERSITE=1' \
    'cd -- "$bundle_dir/backend"' \
    'exec "$bundle_dir/runtime/python/bin/python3.13" -BEs -m app.mcp_server "$@"' \
    > "$stage_package/bin/toksnip-mcp"
chmod 0755 "$stage_package/bin/toksnip-mcp"

STAGE_PLUGIN="$stage_package/share/toksnip/mcp.json" "$bundled_python" -BEs - <<'PY'
import json
import os
from pathlib import Path

path = Path(os.environ["STAGE_PLUGIN"])
data = json.loads(path.read_text())
server = data["mcpServers"]["toksnip-local"]
server.clear()
server.update({
    "type": "stdio",
    "command": "${PLUGIN_ROOT}/../../bin/toksnip-mcp",
    "args": [],
    "cwd": "${PLUGIN_ROOT}",
})
path.write_text(json.dumps(data, indent=2) + "\n")
PY

printf '\nSeeding bundled tokenizer data\n'
TIKTOKEN_CACHE_DIR="$stage_package/tiktoken-cache" "$bundled_python" -BEs - <<'PY'
import tiktoken

for name in ("o200k_base", "o200k_harmony", "cl100k_base"):
    assert tiktoken.get_encoding(name).encode("Toksnip")
PY
# The Llama-style comparison tokenizer (TinyLlama, about 2 MB of vocabulary files, no weights), so
# every default counter works offline. Other Hugging Face tokenizers still download on first use.
HF_HOME="$stage_package/hf-cache" "$bundled_python" -BEs - <<'PY'
from transformers import AutoTokenizer

for model in ("TinyLlama/TinyLlama-1.1B-Chat-v1.0",):
    assert AutoTokenizer.from_pretrained(model).encode("Toksnip")
PY

printf '\nChecking the bundled MCP process\n'
PACKAGE_ROOT="$stage_package" "$bundled_python" -BEs - <<'PY'
import asyncio
import os
import tomllib
from pathlib import Path

from mcp import Client, StdioServerParameters

async def main():
    package = Path(os.environ["PACKAGE_ROOT"])
    params = StdioServerParameters(command=str(package / "bin/toksnip-mcp"))
    async with Client(params) as client:
        metadata = tomllib.loads((package / "backend/pyproject.toml").read_text(encoding="utf-8"))
        assert client.server_info.version == metadata["project"]["version"]
        tools = await client.list_tools()
        result = await client.call_tool(
            "compress_prompt",
            {"text": "Please summarize the report.", "tokenizers": ["gpt-4o"]},
        )
    assert {tool.name for tool in tools.tools} == {
        "list_tokenizers", "analyze_prompt", "compress_prompt", "read_file_compressed", "read_files_compressed"
    }
    assert result.is_error is False
    assert result.structured_content["approval"]["approved_for_use"] is False

asyncio.run(main())
PY

printf '\nCreating archive and checksum\n'
rm -rf -- "$final_package"
rm -f -- "$final_archive" "$final_archive.sha256"
mv -- "$stage_package" "$final_package"
COPYFILE_DISABLE=1 tar -C "$dist_dir" -czf "$final_archive" "$package_name"
(
    cd -- "$dist_dir"
    shasum -a 256 "${package_name}.tar.gz" > "${package_name}.tar.gz.sha256"
)

printf '\nBuilt %s\n' "$final_package"
printf 'Archive %s\n' "$final_archive"
printf 'Checksum %s.sha256\n' "$final_archive"
