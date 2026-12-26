#!/bin/bash
set -euo pipefail

desktop_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
repo_dir="$(cd -- "$desktop_dir/.." && pwd -P)"
build_dir="$desktop_dir/.build"
dist_dir="$desktop_dir/dist"
final_app="$dist_dir/Toksnip.app"
python_version="${TOKSNIP_PYTHON_VERSION:-3.13.5}"
swift_sources=(Toksnip Account Shortcut TextBox HotKey ShortcutSettings PreviewPanel)

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

[[ "$(uname -s):$(uname -m)" == Darwin:arm64 ]] || fail "Build on an Apple Silicon Mac."
[[ "$python_version" == 3.13.* ]] || fail "TOKSNIP_PYTHON_VERSION must select CPython 3.13."
for tool in uv npm xcrun codesign file; do
    command -v "$tool" >/dev/null || fail "Install $tool to build Toksnip."
done
for source in Info.plist server.py stats_api.py account.py generate-icon.swift; do
    [[ -f "$desktop_dir/$source" ]] || fail "Missing desktop/$source."
done
for source in "${swift_sources[@]}"; do
    [[ -f "$desktop_dir/$source.swift" ]] || fail "Missing desktop/$source.swift."
done
[[ -d "$repo_dir/frontend/node_modules" ]] || fail "Run npm ci --prefix frontend before building."

mkdir -p -- "$build_dir" "$dist_dir"
staging="$(mktemp -d "$build_dir/bundle.XXXXXX")"
stage_app="$staging/Toksnip.app"
contents="$stage_app/Contents"
resources="$contents/Resources"
backend="$resources/backend"
python_bundle="$backend/python"
licenses="$backend/licenses"

finish() {
    if [[ $? -eq 0 ]]; then
        rmdir -- "$staging"
    else
        printf 'The incomplete bundle is in %s\n' "$staging" >&2
    fi
}
trap finish EXIT

mkdir -p -- "$contents/MacOS" "$backend/app" "$backend/results" "$licenses"
/usr/bin/plutil -lint "$desktop_dir/Info.plist"
/usr/bin/install -m 0644 "$desktop_dir/Info.plist" "$contents/Info.plist"

printf '\nBuilding the desktop frontend\n'
(
    cd -- "$repo_dir/frontend"
    VITE_API_URL=/ VITE_TOKSNIP_DESKTOP=1 npm run build -- --outDir "$resources/web" --emptyOutDir
)

printf '\nBundling CPython and the runtime dependencies (no torch, no datasets)\n'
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
    -r "$repo_dir/backend/requirements.txt"

/usr/bin/install -m 0644 "$repo_dir"/backend/app/*.py "$backend/app/"
/usr/bin/install -m 0644 "$desktop_dir/server.py" "$desktop_dir/stats_api.py" "$desktop_dir/account.py" "$backend/"
while IFS= read -r -d '' path; do
    git -C "$repo_dir" show "HEAD:$path" > "$backend/results/${path##*/}"
done < <(git -C "$repo_dir" ls-tree -r -z --name-only HEAD -- backend/results)

# Tokenizer vocabularies: copy the ones from a previous `python -m app.prefetch --bundle`, or fetch
# them once now with the bundled Python (needs internet). Either way they end up in app/vocab.
if [[ -d "$repo_dir/backend/app/vocab/tiktoken" && -d "$repo_dir/backend/app/vocab/hf" ]]; then
    /usr/bin/ditto --norsrc "$repo_dir/backend/app/vocab" "$backend/app/vocab"
else
    printf '\nDownloading the tokenizer vocabularies (once, needs internet)\n'
    (cd -- "$backend" && "$bundled_python" -BEs -m app.prefetch --bundle)
fi

# Removes a directory, first copying its licence files into backend/licenses so none are lost.
remove_keeping_licences() {
    local target="$1" found relative
    [[ -e "$target" ]] || return 0
    while IFS= read -r -d '' found; do
        relative="${found#"$python_bundle"/}"
        /bin/cp -- "$found" "$licenses/${relative//\//__}"
    done < <(find "$target" -type f \( -iname 'LICEN[CS]E*' -o -iname 'COPYING*' -o -iname 'NOTICE*' \) -print0)
    rm -rf -- "$target"
}

printf '\nRemoving dead weight (pip, tests, caches, Tk, IDLE, headers, man pages)\n'
for path in \
    "$python_bundle/lib/python3.13/test" \
    "$python_bundle/lib/python3.13/idlelib" \
    "$python_bundle/lib/python3.13/tkinter" \
    "$python_bundle/lib/python3.13/turtledemo" \
    "$python_bundle/lib/python3.13/ensurepip" \
    "$python_bundle/lib/python3.13/lib2to3" \
    "$python_bundle/lib/itcl4.2.4" "$python_bundle/lib/tcl8" "$python_bundle/lib/tcl8.6" \
    "$python_bundle/lib/thread2.8.9" "$python_bundle/lib/tk8.6" \
    "$python_bundle/include" "$python_bundle/share" "$python_bundle/lib/pkgconfig" \
    "$site_packages/pip" ; do
    remove_keeping_licences "$path"
done
rm -f -- "$python_bundle"/lib/python3.13/lib-dynload/_tkinter*.so \
    "$python_bundle"/bin/pip* "$python_bundle"/bin/pydoc* "$python_bundle"/bin/idle* \
    "$python_bundle"/bin/python3-config "$python_bundle"/bin/python3.13-config
while IFS= read -r -d '' path; do
    remove_keeping_licences "$path"
done < <(find "$site_packages" -type d \( -name tests -o -name test \) -prune -print0)
find "$python_bundle" -type d -name __pycache__ -prune -exec rm -rf -- {} +

printf '%s\n' \
    '#!/bin/bash' \
    'set -euo pipefail' \
    'backend="$(cd -- "$(dirname -- "$0")" && pwd -P)"' \
    'exec "$backend/python/bin/python3.13" -BEs "$backend/server.py" "$@"' \
    > "$backend/toksnip-api"
chmod 0755 "$backend/toksnip-api"

printf '\nChecking the runtime offline, with an empty HOME and no torch\n'
offline_home="$(mktemp -d "$build_dir/home.XXXXXX")"
env -i PATH=/usr/bin:/bin HOME="$offline_home" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    HF_HUB_DISABLE_IMPLICIT_TOKEN=1 TOKSNIP_CHECK_BACKEND="$backend" \
    "$bundled_python" -BEs - <<'PY'
import importlib.util
import os
import sys

sys.path.insert(0, os.environ["TOKSNIP_CHECK_BACKEND"])
for name in ("torch", "datasets"):
    assert importlib.util.find_spec(name) is None, f"{name} must not be bundled"

from app import services, tokenizers

for tokenizer_id in ("gpt-4o", "gpt-3.5-4", "llama"):
    assert tokenizers.tokenize("Toksnip", tokenizer_id)["count"] > 0, tokenizer_id
print("ok  token counting: gpt-4o, gpt-3.5-4, llama")

text = ("Please could you kindly summarise the following report. " * 4
        + "\nINFO 2026-01-01 request ok\nINFO 2026-01-01 request ok\nINFO 2026-01-01 request ok\n")
query = "What is the refund policy?"
for method in ("rules", "logs", "query", "auto"):
    result = services.compress_prompt(text, method=method, query=query)
    assert result["compressed"], method
    print(f"ok  {method}")
assert "torch" not in sys.modules and "datasets" not in sys.modules
print("ok  torch and datasets not loaded")
PY
rm -rf -- "$offline_home"

printf '\nBuilding and signing the native app\n'
xcrun --sdk macosx swift "$desktop_dir/generate-icon.swift" \
    "$repo_dir/frontend/public/mark.svg" "$resources/Toksnip.icns"
swift_files=()
for source in "${swift_sources[@]}"; do swift_files+=("$desktop_dir/$source.swift"); done
xcrun --sdk macosx swiftc -swift-version 5 -parse-as-library -O -target arm64-apple-macosx14.0 \
    "${swift_files[@]}" -o "$contents/MacOS/Toksnip"

# Sign after all trimming: each native file inside the bundle first, then the app itself.
while IFS= read -r -d '' path; do
    if file -b -- "$path" | grep -q 'Mach-O'; then
        /usr/bin/codesign --force --sign - --timestamp=none "$path"
    fi
done < <(find "$stage_app" -type f \( -perm -u+x -o -name '*.so' -o -name '*.dylib' \) -print0)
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
