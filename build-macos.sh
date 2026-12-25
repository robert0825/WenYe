#!/usr/bin/env bash
set -euo pipefail
python3 -m pip install -r requirements.txt pyinstaller
python3 -m PyInstaller --noconfirm --clean --windowed --name WenYe --exclude-module torch --exclude-module pandas --exclude-module scipy --exclude-module matplotlib wenye_qt.py
ditto -c -k --sequesterRsrc --keepParent dist/WenYe.app dist/WenYe-macOS.zip
