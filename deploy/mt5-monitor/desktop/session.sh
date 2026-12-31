#!/bin/bash
# One unprivileged desktop. No order submission or broker login in this supervisor.
set -euo pipefail
umask 077
if [[ ! ${DESKTOP_PIN:-} =~ ^[a-zA-Z0-9]{8}$ ]]; then
    echo "Set DESKTOP_PIN to exactly eight random ASCII letters or digits." >&2
    exit 64
fi
if [[ ! -w "$HOME" || "$HOME" != /home/desk || "$WINEPREFIX" != /home/desk/.wine ]]; then
    echo "Check ownership of the dedicated desktop volume." >&2
    exit 73
fi
printf '%s\n' "$DESKTOP_PIN" | tigervncpasswd -f > /tmp/vnc-pass
unset DESKTOP_PIN
export XDG_RUNTIME_DIR=/tmp/desk-runtime
mkdir -m 700 -p "$XDG_RUNTIME_DIR"
touch "$XAUTHORITY"
cookie=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
printf 'add :1 . %s\n' "$cookie" | xauth -q
unset cookie
children=()
finish() {
    trap - TERM INT EXIT
    if [[ -n ${terminal_pid:-} ]] && kill -0 "$terminal_pid" 2>/dev/null; then
        timeout 15s wineboot -e >/dev/null 2>&1 || true
    fi
    for pid in "${children[@]}"; do kill "$pid" 2>/dev/null || true; done
}
trap 'exit 0' TERM INT
trap finish EXIT
Xtigervnc :1 -desktop 'GoldLogic demo' -geometry 1366x800 -depth 24 \
    -localhost=1 -rfbport 5901 -SecurityTypes VncAuth -PasswordFile /tmp/vnc-pass \
    -AcceptCutText=0 -SendCutText=0 -nolisten tcp -auth "$XAUTHORITY" &
children+=("$!")
for n in {1..50}; do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep 0.2
done
xdpyinfo >/dev/null
dbus-run-session -- openbox &
children+=("$!")
websockify --web=/usr/share/novnc 6080 127.0.0.1:5901 &
children+=("$!")

folder="$WINEPREFIX/drive_c/MT5-Demo"
if [[ -f "$folder/terminal64.exe" ]]; then
    mkdir -p "$folder/MQL5/Experts"
    install -m 600 /opt/goldlogic/GoldLogicDemoMonitor.ex5 "$folder/MQL5/Experts/"
    install -m 600 /opt/goldlogic/monitor.ini "$folder/"
    echo "Starting the dedicated demo terminal with automated trading disabled."
    wine "$folder/terminal64.exe" /portable '/config:C:\MT5-Demo\monitor.ini' >/dev/null 2>&1 &
    terminal_pid=$!
    children+=("$terminal_pid")
else
    echo "Desktop available for manual demo installation. No terminal installed at C:\MT5-Demo."
    xmessage -center -buttons 'OK:0' 'Demo setup only. Run the installer from your SSH session. Choose C:\MT5-Demo. Close MT5 after setup. Restart just this container before signing in.' &
fi
# Dropping the SSH tunnel does not end the session. A failed child restarts only this container.
wait -n "${children[@]}" || true
echo "A supervised process exited. Check the demo session after restart." >&2
sleep 10
exit 1
