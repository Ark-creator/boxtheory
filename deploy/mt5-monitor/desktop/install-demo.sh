#!/bin/bash
# Accept only a manually selected, locally verified installer via stdin.
set -euo pipefail
umask 077
unset DESKTOP_PIN
if [[ ! ${1:-} =~ ^[A-Fa-f0-9]{64}$ || -t 0 ]]; then
    echo "Supply the installer's SHA-256 digest and stream the installer on stdin." >&2
    exit 64
fi
if [[ "$WINEPREFIX" != /home/desk/.wine || -e "$WINEPREFIX/drive_c/MT5-Demo/terminal64.exe" ]]; then
    echo "Refusing to install over an existing terminal or into an unexpected prefix." >&2
    exit 73
fi
xdpyinfo >/dev/null
mkdir /tmp/mt5-installer-lock || { echo "Another installation may be running." >&2; exit 75; }
setup=/tmp/mt5-installer-lock/mt5setup.exe
trap 'rm -f -- /tmp/mt5-installer-lock/mt5setup.exe; rmdir /tmp/mt5-installer-lock' EXIT
head -c 104857601 > "$setup"
if [[ $(stat -c %s "$setup") -gt 104857600 || "$(head -c 2 "$setup")" != MZ ]]; then
    echo "Expected a Windows web installer no larger than 100 MiB." >&2
    exit 65
fi
printf '%s  %s\n' "$1" "$setup" | sha256sum --check --status || { echo "Digest mismatch." >&2; exit 65; }
echo 'Complete the installer in the private desktop and set its folder to C:\MT5-Demo.'
wine "$setup" </dev/null
