# GoldLogic · MT5 demo account monitor

**This package displays demo snapshots. It has no trading engine or order controls.** A running dashboard cannot keep MT5 signed in, send an order or move a stop. The hosted dashboard starts empty. It needs a running MT5 terminal with the [demo publisher](terminal/README.md) before it can show any prices.

**On an existing shared VPS**, start with the [capacity check and staged setup](SHARED-VPS.md). The optional Linux desktop lives in a separate Compose project. Deploying this directory's monitor alone will never start Wine or MT5.

## Choose a host

| Component | Where it runs | What it can do |
|---|---|---|
| Account monitor | Existing Linux VPS under Dokploy | Show the latest snapshot in a phone or desktop browser |
| Demo publisher | A dedicated chart in MT5 on an always-on host | Send prices, broker-reported account totals and open gold positions to the monitor over HTTPS |
| Bear | Existing offline research scripts | Evaluate archived prices. There is no Bear order handler in this package |
| MT5 mobile | Your phone | Check broker records independently and manage positions if your login has trading permission |

For the current project I would use a dedicated Windows VPS for the terminal and a future demo execution engine. MetaQuotes publishes [Windows Python integration packages](https://pypi.org/project/MetaTrader5/) and its [Python connection](https://www.mql5.com/en/docs/python_metatrader5/mt5initialize_py) relies on a terminal. Keeping both in one user session simplifies restart testing. Only the dashboard needs Dokploy.

For a single Linux VPS, MetaQuotes also documents [running MT5 under Wine](https://www.metatrader5.com/en/terminal/help/start_advanced/install_linux). The optional desktop pilot supplies the graphical session. It uses the read-only MQL5 publisher and leaves the Python bridge out. Keep the terminal isolated from the web container and never expose a remote desktop to the public internet.

## Deploy the monitor in Dokploy

1. Use a private source repository. With the standalone monitor ZIP, extract it at that repository's root. The Compose path is `./compose.yaml`. If using the existing project repository instead, select `./deploy/mt5-monitor/compose.yaml`. Keep the build context inside the monitor directory. Exclude trading credentials, archives and existing app environment files.
2. In a Dokploy project, create a [Docker Compose service](https://docs.dokploy.com/docs/core/docker-compose) using the source repository and Compose path above. Choose Compose with local build support. Leave the replica count at one. The service keeps only the newest snapshot in memory and starts empty after every restart.
3. In Dokploy's environment settings create two different random secrets, `VIEW_PASSWORD` and `INGEST_TOKEN`. Each must be 32–128 ASCII letters and digits. Generate independent values with a password manager or run `openssl rand -hex 32` twice on a trusted device. The viewer uses the first secret. Only the MT5 publisher needs the second. No MT5 password, server name, account ID, bridge token or Laravel key goes into Dokploy.
4. In [Domains](https://docs.dokploy.com/docs/core/docker-compose/domains), assign the **monitor** service a dedicated hostname at path `/` and container port **8080**. Enable HTTPS with a valid certificate. Restrict access to your VPN or trusted networks, including the MT5 host. Allow direct HTTPS delivery to `/ingest` without sign-in redirects. Ensure the proxy replaces `X-Forwarded-Proto` with the actual scheme and forwards the Authorization header. Do not publish port 8080 or the trading bridge's port 8710 on the host. Keep unrelated containers off the monitor's internal network.
5. Deploy and check `https://your-host/healthz` for HTTP 204. This tests the web process only. A fresh browser at `https://your-host/` should require username **viewer** and `VIEW_PASSWORD`. A 403 usually means the trusted HTTPS proxy header is missing. Use a private browser window on shared devices and close it after use.
6. Follow the [terminal instructions](terminal/README.md) on an explicitly chosen demo account. Leave Algo Trading disabled for this monitor. It only needs read access and permission to send outbound HTTPS requests to your monitor. Use a dedicated terminal profile and avoid exposing the publisher token in screenshots or logs.

## Verify before relying on the display

- Without the publisher the page should say it is waiting. No trade history or replay data ships in the dashboard container. The status of the publisher cannot confirm that any trading robot is functioning.
- Compare the displayed currency, equity, balance, spread, broker time, M1 candles and each position with MT5. The account totals cover all symbols. The chart and open P&L cover XAUUSD-STDc alone. The monitor displays the broker's original account units, including cent units when applicable. It never converts a cent balance into dollars.
- The publisher sends about every ten seconds and the browser polls every five. A browser read failure changes the status to disconnected. Stop the publisher and verify a stale warning after 35 seconds without a new snapshot. An unchanged quote triggers a separate warning after 45 seconds of observation. Check the broker timestamp after startup or a market closure. This check only knows changes since the monitor started.
- Restart the dashboard, then test a server reboot and disconnect the remote desktop without signing out. Verify that MT5 reconnects to the intended demo account and that fresh snapshots resume with the laptop off. If MT5 is on the laptop, closing it stops the feed.
- Verify independently using MT5 on [Android](https://www.metatrader5.com/en/mobile-trading/android/help/trade) or [iPhone](https://www.metatrader5.com/en/mobile-trading/iphone/help/trade). The dashboard has no order entry, emergency stop, push alerts or history service. Anyone with the publisher secret can impersonate a publisher. Rotate it if exposed.

## What unattended Bear trading would require

The existing app's Auto Trader controls and RSI demo launcher implement other strategies. Starting them does not run Bear. Keep automatic execution disabled. For future demo evaluation, the missing pieces are a continuous implementation of the frozen Bear rules, order ownership and duplicate prevention, reconciliation after reconnects, account and data freshness checks, broker-side protection, a separate pause control, independent alerts and failure testing.

An authorized trader would sign in directly in the VPS terminal. An [investor password](https://www.metatrader5.com/en/terminal/help/startworking/authorization) allows observation only. A future trading engine needs trading permission and explicit algorithmic trading authorization. Check the broker's rules for the account and automated strategies. Keep trading credentials out of the browser and chat.

[MetaTrader's stop documentation](https://www.metatrader5.com/en/terminal/help/trading/general_concept) explains what remains when the platform stops. Previously accepted broker-side stop loss and take profit levels remain in force. Dynamic trailing and locally managed exits stop updating. A manual close in the phone app does not by itself disable a running strategy's future entries.

## Local checks

The full workspace contains an offline `preview.html` built from five selected Bear replay snapshots. It uses the saved USD-equivalent model and never contacts the dashboard. The standalone deployment ZIP intentionally omits the preview and archived prices.

- With Node 24 run `node --test server.test.mjs` in the monitor directory to test the HTTP interface in memory.
- From the project root with the research Python environment run `python -B deploy/mt5-monitor/build_preview.py`. Run `node deploy/mt5-monitor/check-preview.mjs` to regenerate screenshots and test layouts, examples and simulated feed states. Set `CHROME_PATH` if Chrome is installed elsewhere.
- Local checks included an MQL5 compile, YAML parsing, five server tests and Chrome checks at 320, 390 and 1,366 pixels. Docker image building, Dokploy routing, the VPS session and end-to-end demo delivery still require verification on the target hosts.
