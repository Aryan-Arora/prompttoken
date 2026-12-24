#!/bin/bash
set -euo pipefail

desktop_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
build_dir="$desktop_dir/.build"
dist_dir="$desktop_dir/dist"
app="$dist_dir/Toksnip.app"
dmg_name="Toksnip-macos-arm64.dmg"
dmg="$dist_dir/$dmg_name"

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

[[ "$(uname -s)" == Darwin ]] || fail "Make the DMG on a Mac."
[[ -d "$app" ]] || fail "Build the app first: desktop/build-macos.sh"
for tool in hdiutil shasum codesign; do
    command -v "$tool" >/dev/null || fail "Missing $tool."
done

mkdir -p -- "$build_dir"
staging="$(mktemp -d "$build_dir/dmg.XXXXXX")"
mount_point=""
cleanup() {
    if [[ -n "$mount_point" ]] && mount | grep -q " on $mount_point "; then
        hdiutil detach "$mount_point" -quiet || true
    fi
    rm -rf -- "$staging" "$staging.dmg"
    if [[ -n "$mount_point" ]]; then
        rmdir -- "$mount_point" 2>/dev/null || true
    fi
}
trap cleanup EXIT

/usr/bin/ditto --norsrc "$app" "$staging/Toksnip.app"
ln -s /Applications "$staging/Applications"
cat > "$staging/Read me first.txt" <<'TEXT'
Toksnip for Apple Silicon Macs (macOS 14 or later)

Install
1. Drag Toksnip into the Applications folder.
2. Open Applications and double-click Toksnip. macOS blocks it the first time, because this
   version is not signed with an Apple Developer ID and is not notarized.
3. Open System Settings > Privacy & Security, scroll to the message about Toksnip, click
   "Open Anyway", then click Open.
4. Choose your shortcut when Toksnip asks. ⌘⇧K is suggested. You can change it later from the
   menu bar icon: "Change Shortcut…".

Replace text
- Select text in an app, press your shortcut, and Toksnip shows the shorter version with the
  tokens saved. Return replaces the selection, ⌘C copies it, Esc cancels.
- To let Toksnip replace selected text, turn on Toksnip in System Settings > Privacy & Security >
  Accessibility.
- Without Accessibility, copy your text first, press the shortcut, and use Copy in the preview.
- Terminals, including Claude Code, cannot have selected text replaced. Use Copy, then paste.

After an update
macOS may ask for Accessibility again. Remove the old Toksnip entry in Accessibility, then add
Toksnip again.
TEXT

rm -f -- "$dmg" "$dmg.sha256" "$dist_dir/$dmg_name.sha256"
hdiutil create -quiet -volname "Toksnip" -srcfolder "$staging" -fs HFS+ \
    -format UDZO -imagekey zlib-level=9 -ov "$staging.dmg"
mv -- "$staging.dmg" "$dmg"

# The checksum file names the DMG by its bare name, so `shasum -a 256 -c` works from dist.
(cd -- "$dist_dir" && shasum -a 256 "$dmg_name" > "$dmg_name.sha256")
(cd -- "$dist_dir" && shasum -a 256 -c "$dmg_name.sha256")

# Verify what a user would get: mount read-only, privately, and check the app inside.
mount_point="$(mktemp -d "$build_dir/mount.XXXXXX")"
hdiutil attach -readonly -nobrowse -noautoopen -quiet -mountpoint "$mount_point" "$dmg"
[[ -d "$mount_point/Toksnip.app" ]] || fail "The DMG has no Toksnip.app."
[[ -L "$mount_point/Applications" ]] || fail "The DMG has no Applications link."
[[ -f "$mount_point/Read me first.txt" ]] || fail "The DMG has no Read me first.txt."
codesign --verify --deep --strict "$mount_point/Toksnip.app"
hdiutil detach "$mount_point" -quiet
rmdir -- "$mount_point"
mount_point=""

printf '\nBuilt %s (%s)\n' "$dmg" "$(du -h "$dmg" | cut -f1)"
printf 'Checksum %s\n' "$dmg.sha256"
