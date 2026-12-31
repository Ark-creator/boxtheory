# Build from the monitor directory on a separate linux/amd64 builder.
FROM debian:trixie-slim
RUN test "$(dpkg --print-architecture)" = amd64 \
    && dpkg --add-architecture i386 \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        bash ca-certificates dbus-x11 fonts-liberation fonts-wine novnc openbox \
        tigervnc-standalone-server tigervnc-tools websockify wine wine64 wine32:i386 \
        x11-utils xauth xfonts-base xkb-data \
    && apt-get clean && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 desk \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash desk \
    && chmod 0700 /home/desk
ENV HOME=/home/desk DISPLAY=:1 XAUTHORITY=/tmp/.Xauthority \
    WINEPREFIX=/home/desk/.wine WINEARCH=win64 WINEDEBUG=-all \
    LANG=C.UTF-8 TZ=Etc/UTC
COPY desktop/session.sh desktop/install-demo.sh desktop/monitor.ini terminal/GoldLogicDemoMonitor.ex5 /opt/goldlogic/
RUN sed -i 's/\r$//' /opt/goldlogic/*.sh \
    && chmod 0555 /opt/goldlogic/*.sh \
    && test -s /usr/share/novnc/vnc.html \
    && for bin in Xtigervnc tigervncpasswd websockify dbus-run-session openbox wine wineboot xauth xdpyinfo xmessage; do command -v "$bin" >/dev/null || exit 1; done
WORKDIR /home/desk
USER 10001:10001
# This tests the desktop only. Terminal and publisher status require separate checks.
HEALTHCHECK --interval=30s --timeout=6s --start-period=30s --retries=3 \
    CMD xdpyinfo >/dev/null && python3 -c "import http.client as h; c=h.HTTPConnection('127.0.0.1',6080,timeout=3); c.request('GET','/vnc.html'); assert c.getresponse().status==200"
ENTRYPOINT ["/opt/goldlogic/session.sh"]
