#!/bin/bash
set -euo pipefail

desktop_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
repo_dir="$(cd -- "$desktop_dir/.." && pwd -P)"
build_dir="$desktop_dir/.build"
dist_dir="$desktop_dir/dist"
final_app="$dist_dir/Toksnip.app"
python_version="${TOKSNIP_PYTHON_VERSION:-3.13.5}"

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

[[ "$(uname -s):$(uname -m)" == Darwin:arm64 ]] || fail "Build on an Apple Silicon Mac."
[[ "$python_version" == 3.13.* ]] || fail "TOKSNIP_PYTHON_VERSION must select CPython 3.13."
for tool in uv npm xcrun codesign; do
    command -v "$tool" >/dev/null || fail "Install $tool to build Toksnip."
done
for source in Info.plist Toksnip.swift Shortcut.swift server.py generate-icon.swift; do
    [[ -f "$desktop_dir/$source" ]] || fail "Missing desktop/$source."
done
[[ -d "$repo_dir/frontend/node_modules" ]] || fail "Run npm ci --prefix frontend before building."

mkdir -p -- "$build_dir" "$dist_dir"
staging="$(mktemp -d "$build_dir/bundle.XXXXXX")"
stage_app="$staging/Toksnip.app"
contents="$stage_app/Contents"
resources="$contents/Resources"
backend="$resources/backend"
python_bundle="$backend/python"

finish() {
    if [[ $? -eq 0 ]]; then
        rmdir -- "$staging"
    else
        printf 'The incomplete bundle is in %s\n' "$staging" >&2
    fi
}
trap finish EXIT

mkdir -p -- "$contents/MacOS" "$backend/app" "$backend/results" "$backend/tiktoken-cache"
/usr/bin/plutil -lint "$desktop_dir/Info.plist"
/usr/bin/install -m 0644 "$desktop_dir/Info.plist" "$contents/Info.plist"

printf '\nBuilding the desktop frontend\n'
(
    cd -- "$repo_dir/frontend"
    VITE_API_URL=/ VITE_TOKSNIP_DESKTOP=1 npm run build -- --outDir "$resources/web" --emptyOutDir
)

printf '\nBundling CPython and runtime dependencies\n'
export UV_PYTHON_INSTALL_DIR="$build_dir/python-runtime"
uv python install --no-config --no-bin "$python_version"
managed_python="$(uv python find --no-config --no-project --managed-python "$python_version")"
managed_root="$(cd -- "$(dirname -- "$managed_python")/.." && pwd -P)"
/usr/bin/ditto --norsrc "$managed_root" "$python_bundle"

bundled_python="$python_bundle/bin/python3.13"
site_packages="$("$bundled_python" -BEs -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
case "$site_packages" in
    "$python_bundle/"*) ;;
    *) fail "CPython resolved its package directory outside the app bundle." ;;
esac

MACOSX_DEPLOYMENT_TARGET=14.0 uv pip install --no-config --python "$bundled_python" \
    --target "$site_packages" --link-mode copy \
    -r "$repo_dir/backend/requirements.txt" -r "$repo_dir/backend/requirements-ml.txt"

/usr/bin/install -m 0644 "$repo_dir"/backend/app/*.py "$backend/app/"
/usr/bin/install -m 0644 "$desktop_dir/server.py" "$backend/server.py"
while IFS= read -r -d '' path; do
    git -C "$repo_dir" show "HEAD:$path" > "$backend/results/${path##*/}"
done < <(git -C "$repo_dir" ls-tree -r -z --name-only HEAD -- backend/results)

printf '%s\n' \
    '#!/bin/bash' \
    'set -euo pipefail' \
    'backend="$(cd -- "$(dirname -- "$0")" && pwd -P)"' \
    'exec "$backend/python/bin/python3.13" -BEs "$backend/server.py" "$@"' \
    > "$backend/toksnip-api"
chmod 0755 "$backend/toksnip-api"

printf '\nChecking the Python runtime and seeding tokenizer data\n'
TIKTOKEN_CACHE_DIR="$backend/tiktoken-cache" "$bundled_python" -BEs - <<'PY'
from importlib.metadata import version

import datasets
import tiktoken
import torch
from transformers import AutoModelForCausalLM, AutoModelForQuestionAnswering, AutoTokenizer

assert torch.tensor([1]).item() == 1
print(f"Bundled Torch {version('torch')} and Transformers {version('transformers')}")
for name in ("o200k_base", "o200k_harmony", "cl100k_base"):
    assert tiktoken.get_encoding(name).encode("Toksnip")
PY

printf '\nBuilding and signing the native app\n'
xcrun --sdk macosx swift "$desktop_dir/generate-icon.swift" \
    "$repo_dir/frontend/public/mark.svg" "$resources/Toksnip.icns"
xcrun --sdk macosx swiftc -swift-version 5 -parse-as-library -O -target arm64-apple-macosx14.0 \
    "$desktop_dir/Toksnip.swift" "$desktop_dir/Shortcut.swift" -o "$contents/MacOS/Toksnip"
/usr/bin/codesign --force --sign - --timestamp=none "$stage_app"
/usr/bin/codesign --verify --deep --strict "$stage_app"

if [[ -e "$final_app" ]]; then
    previous_dir="$(mktemp -d "$build_dir/previous.XXXXXX")"
    mv -- "$final_app" "$previous_dir/Toksnip.app"
    if ! mv -- "$stage_app" "$final_app"; then
        mv -- "$previous_dir/Toksnip.app" "$final_app"
        rmdir -- "$previous_dir"
        fail "Could not replace Toksnip.app."
    fi
    printf 'Previous build retained in %s\n' "$previous_dir"
else
    mv -- "$stage_app" "$final_app"
fi
printf '\nBuilt %s\n' "$final_app"
