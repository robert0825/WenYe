#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
out="${WENYE_DIST:-$root/dist}"
mkdir -p "$out"
work=$(mktemp -d)
python3 -m PyInstaller --noconfirm --clean --onefile --name WenYe \
    --specpath "$work" --workpath "$work/work" --distpath "$work/bin" \
    --exclude-module torch --exclude-module pandas --exclude-module scipy \
    --exclude-module matplotlib --exclude-module numpy --exclude-module PIL \
    --paths "$root" "$root/wenye_qt.py"
install -m 0755 "$work/bin/WenYe" "$out/WenYe"
install -m 0644 "$root/branding/WenYe-512.png" "$work/bin/WenYe.png"
install -m 0644 "$root/branding/WenYe.svg" "$work/bin/WenYe.svg"
install -m 0644 "$root/packaging/linux/WenYe.desktop" "$work/bin/WenYe.desktop"
install -m 0755 "$root/packaging/linux/install.sh" "$work/bin/install.sh"
tar -czf "$out/WenYe-linux-x86_64.tar.gz" -C "$work/bin" \
    WenYe WenYe.png WenYe.svg WenYe.desktop install.sh
