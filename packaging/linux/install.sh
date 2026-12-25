#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"

data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
executable="$HOME/.local/bin/WenYe"
desktop="$data_dir/applications/WenYe.desktop"
install -Dm755 WenYe "$executable"
install -Dm644 WenYe.svg "$data_dir/icons/hicolor/scalable/apps/WenYe.svg"
install -Dm644 WenYe.png "$data_dir/icons/hicolor/512x512/apps/WenYe.png"

# Use an absolute path even on desktops without ~/.local/bin in PATH.
# Escape Exec field codes, shell metacharacters and desktop entry backslashes.
exec_path=$(printf '%s' "$executable" | sed 's/%/%%/g; s/["`$\\]/\\&/g; s/\\/\\\\/g')
mkdir -p -- "$data_dir/applications"
{
    sed '/^Exec=/d' WenYe.desktop
    printf '\nExec="%s" %%F\n' "$exec_path"
} > "$desktop"
printf '文页已安装到 %s。可从应用菜单启动。\n' "$executable"
