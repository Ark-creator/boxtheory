# MT5 demo monitor

This optional Expert Advisor (EA) publishes a demo account snapshot to your own dashboard. It has no trading functions and runs independently of Bear. Keep Algo Trading and DLL imports off for this monitor.

1. Deploy the dashboard first. Use a trusted HTTPS domain that serves `/ingest` directly without redirects. Synchronize Windows and server clocks. The dashboard accepts a 30-second difference between its clock and the EA's [TimeGMT](https://www.mql5.com/en/docs/dateandtime/timegmt) timestamp.
2. In a dedicated MT5 demo terminal, choose **File → Open Data Folder**. Copy [GoldLogicDemoMonitor.mq5](GoldLogicDemoMonitor.mq5) into `MQL5/Experts`. Open it in MetaEditor and compile with F7. The Windows MetaEditor compilation check produced zero errors and zero warnings. Broker connectivity and delivery to a deployed endpoint still need a demo test.
3. In **Tools → Options → Expert Advisors**, enable **Allow WebRequest for listed URL** and add the exact trusted origin, such as `https://monitor.example.com`. [MetaQuotes documents this permission and the Strategy Tester limitation](https://www.mql5.com/en/docs/network/webrequest).
4. Sign in to the intended demo account. Attach one monitor to a separate **XAUUSD-STDc** chart. Use these inputs.

| Input | Value |
|---|---|
| `InpLogin` | Exact numeric demo login |
| `InpServer` | Exact broker demo server name |
| `InpOrigin` | Same HTTPS origin as above, with no port, path or trailing slash |
| `InpPublishToken` | The dashboard's `INGEST_TOKEN`, 32–128 ASCII letters and digits, distinct from `VIEW_PASSWORD` |

Keep broker passwords out of these inputs. MT5 may retain EA inputs locally. Protect the Windows profile, avoid exporting presets, templates or logs, and rotate the token if disclosed.

Every ten seconds the EA sends account-wide balance, equity and currency, the gold bid and ask, up to 50 open gold positions and 10–90 [completed M1 bars](https://www.mql5.com/en/docs/series/copyrates). Prices and position labels use broker time. The EA omits account identifiers and ticket numbers. Paused markets can show an unchanged quote despite a fresh connection.

Check the **Experts** tab for delivery status and compare the dashboard with MT5. Remove the EA to stop updates and verify that the dashboard indicates stale data. The terminal and chart must remain running on the VPS.
