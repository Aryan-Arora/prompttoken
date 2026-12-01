#!/bin/bash
set -euo pipefail

package_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
install_dir="${TOKSNIP_MCP_INSTALL_DIR:-$HOME/.local/share/toksnip-mcp}"
bin_dir="${TOKSNIP_MCP_BIN_DIR:-$HOME/.local/bin}"

fail() {
    printf 'Toksnip MCP installer: %s\n' "$*" >&2
    exit 1
}

case "$install_dir" in
    ""|/|"$HOME") fail "Refusing unsafe install directory: $install_dir" ;;
esac
case "$bin_dir" in
    ""|/) fail "Refusing unsafe command directory: $bin_dir" ;;
esac

[[ -x "$package_dir/bin/toksnip-mcp" ]] || fail "The runtime package is incomplete."
[[ -d "$package_dir/runtime/python" ]] || fail "The bundled Python runtime is missing."
[[ -f "$package_dir/share/toksnip/plugin.json" ]] || fail "The plugin package is missing."

parent_dir="$(dirname -- "$install_dir")"
mkdir -p -- "$parent_dir" "$bin_dir"
staging_dir="$(mktemp -d "$parent_dir/.toksnip-mcp-install.XXXXXX")"
backup_dir=""

finish() {
    status=$?
    if [[ -d "$staging_dir" ]]; then
        rm -rf -- "$staging_dir"
    fi
    if [[ $status -ne 0 && -n "$backup_dir" && -d "$backup_dir" && ! -e "$install_dir" ]]; then
        mv -- "$backup_dir" "$install_dir"
    fi
    exit "$status"
}
trap finish EXIT

/usr/bin/ditto --norsrc "$package_dir" "$staging_dir/package"

if [[ -e "$install_dir" ]]; then
    backup_dir="$install_dir.previous.$(date +%Y%m%d%H%M%S)"
    [[ ! -e "$backup_dir" ]] || fail "Backup path already exists: $backup_dir"
    mv -- "$install_dir" "$backup_dir"
fi
mv -- "$staging_dir/package" "$install_dir"

command_path="$bin_dir/toksnip-mcp"
if [[ -e "$command_path" && ! -L "$command_path" ]]; then
    fail "$command_path already exists and is not a symbolic link."
fi
ln -sfn -- "$install_dir/bin/toksnip-mcp" "$command_path"

trap - EXIT
rm -rf -- "$staging_dir"

printf '\nInstalled Toksnip MCP\n'
printf 'Command: %s\n' "$command_path"
printf 'Plugin:  %s\n' "$install_dir/share/toksnip"
if [[ -n "$backup_dir" ]]; then
    printf 'Previous installation: %s\n' "$backup_dir"
fi
printf '\nThe installer did not edit any MCP host configuration. Add the plugin path above through your host when you are ready.\n'
