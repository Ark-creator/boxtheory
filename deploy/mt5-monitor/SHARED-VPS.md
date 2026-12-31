# Shared Hostinger VPS · MT5 demo pilot

**Start with a read-only capacity check.** Hostinger [lists KVM 2](https://www.hostinger.com/vps-hosting) at 2 vCPUs, 8 GB RAM and 100 GB NVMe. Confirm your assigned resources and available capacity. Existing app builds, scheduled jobs and database peaks share that allowance.

## 1. Measure before changing the VPS

In hPanel open **VPS → Manage → Server usage**. Check the [last week of CPU and RAM](https://www.hostinger.com/support/5726606-how-to-use-the-vps-dashboard-in-hostinger/), including your busiest deployment and backup hours. Check disk usage too. Redact usernames, hostnames, IPs, account numbers and app details before sharing graphs.

Open [check-host.sh](ops/check-host.sh), review it and paste the whole block into the Hostinger browser terminal. Alternatively, from the extracted package on the VPS run `sh ops/check-host.sh`. From a trusted Windows workstation with an existing SSH alias you can use this PowerShell command from the package directory.

```powershell
Get-Content -Raw -LiteralPath .\ops\check-host.sh | ssh -T YOUR_EXISTING_ALIAS "tr -d '\r' | sh"
```

It reads aggregate resource data, takes a three-second CPU sample and checks the local Docker socket. It has no installation, restart or configuration steps. A single sample cannot show peak demand. Use the graphs as well.

| Optional service | CPU cap | Memory cap | Process cap | Logs |
|---|---:|---:|---:|---:|
| Read-only dashboard | 0.25 core | 256 MiB | 64 | 2 × 5 MB |
| Wine desktop with one demo terminal | 0.80 core | 2 GiB | 256 | 2 × 5 MB |

These are proposed [container limits](https://docs.docker.com/reference/compose-file/container-spec/). They are neither measured usage nor a guarantee MT5 will fit. Together they allow up to 1.05 CPU cores and 2.25 GiB, excluding host overhead, image pulls and builds. For an initial conservative screen I would look for at least 1.25 cores and 3 GiB available during existing peak work, plus 15 GiB disk headroom, before even trying both. These are trial margins I chose, not vendor requirements. If usage is already high, there is sustained swapping, or existing apps are critical, keep the desktop on a separate machine. No automatic cleanup, host reboot, firewall change or Docker restart belongs in this pilot.

## 2. Start with just the monitor

Deploy [the main Compose service](compose.yaml) in its own Dokploy project following the [monitor setup](README.md#deploy-the-monitor-in-dokploy). Review the local image build separately because runtime limits do not cap builds. Keep the existing app projects and domains unchanged. Use Docker Compose mode and a dedicated HTTPS domain for this dashboard only.

On the VPS run `sh ops/verify-stage.sh monitor` from the package directory once healthy. Compare resource graphs, app response times and error counts with the baseline. If you have no spare capacity, stop here. The monitor has no way to produce quotes until it receives demo snapshots.

## 3. Optional private desktop

Use only for an initial demo test. Requires an x86-64 Linux host with a conventional Docker bridge and authorized SSH local forwarding. The [desktop Compose file](desktop/compose.yaml) runs a separate unprivileged Debian container with Wine, Openbox, TigerVNC and noVNC. Its only persistent volume contains the desktop user's home. It has no host mounts, published ports, trading bridge or public domain. It still relies on the VPS for uptime and resources. A shared host administrator can access the volume. Keep real accounts off this pilot.

**Build on a separate machine** with Docker BuildKit, from the extracted package root. Use your own private registry and an authenticated builder. Substitute your private image name.

```sh
docker buildx build --platform linux/amd64 -f desktop/Dockerfile -t YOUR_REGISTRY/goldlogic-desktop:demo1 --push .
```

The build includes the demo publisher, excludes account information and does not redistribute the MT5 installer. Check the build result and use the image's digest for deployment. In a **new, separate** Dokploy Compose project select `./desktop/compose.yaml` or use the file contents as raw Compose. Configure your private registry and supply these settings privately.

| Setting | Value |
|---|---|
| MT5_DESKTOP_IMAGE | Private registry image pinned by digest |
| DESKTOP_PIN | Separate random eight-character password using ASCII letters and digits |

VNC [uses only eight significant characters](https://manpages.debian.org/trixie/tigervnc-tools/tigervncpasswd.1.en.html). SSH supplies the primary protection. The PIN is an extra check. Keep it distinct from every account and monitor credential. Do not add a domain to this service. Do not attach it to a shared proxy network. Check Dokploy's [network and label behavior](https://docs.dokploy.com/docs/core/docker-compose/domains) before deploying. Leave additional automatic network injection off. Wait for desktop health, then run `sh ops/verify-stage.sh desktop` on the VPS. Stop if it fails. This check verifies limits, one network with one container, no published ports, and the disabled Traefik label. It prints a private address for your own use.

## 4. Reach the private desktop

Use the address from step 3 and your existing SSH alias. In a local terminal run the following command, replacing both uppercase placeholders.

```sh
ssh -N -T -o ExitOnForwardFailure=yes -L 127.0.0.1:15908:PRIVATE_CONTAINER_IP:6080 YOUR_EXISTING_ALIAS
```

Keep it open. On that same device open `http://127.0.0.1:15908/vnc.html` in a browser and enter the desktop PIN. [SSH local forwarding](https://man.openbsd.org/ssh#L) carries traffic to the private [Docker bridge](https://docs.docker.com/engine/network/drivers/bridge/). The desktop's internal IP can change after a redeploy. Re-run the check before reconnecting. Never route the desktop through a public URL. Do not open host ports 5901, 6080 or 15908.

## 5. Install a verified MT5 client once

Use a trusted installer directly from MetaQuotes or your broker. On Windows, check its signature and publisher before proceeding. Obtain its SHA-256 digest locally and transfer only that installer to a private folder on the VPS over your own SSH connection. No passwords or broker account files go in the image or the installer transfer.

```powershell
Get-AuthenticodeSignature -LiteralPath .\mt5setup.exe | Format-List Status,SignerCertificate
Get-FileHash -Algorithm SHA256 -LiteralPath .\mt5setup.exe
```

On the VPS, with your browser desktop open, run the following from the installer's private folder. Substitute your locally verified digest. The helper rejects a digest mismatch, an unexpected file format, a file larger than 100 MiB or an existing installation at the designated location.

```sh
(
  set -eu
  set -- $(docker --host unix:///var/run/docker.sock ps -q --filter label=org.goldlogic.demo.desktop=1)
  [ "$#" -eq 1 ] || { echo 'Expected exactly one running demo desktop'; exit 1; }
  docker --host unix:///var/run/docker.sock exec -i "$1" /opt/goldlogic/install-demo.sh YOUR_VERIFIED_SHA256 < ./mt5setup.exe
)
```

In the installer choose **Settings** and the exact path `C:\MT5-Demo`. Finish installation, close any automatically launched terminal before signing in and restart only this desktop service in Dokploy. The supervisor starts the installed terminal in [portable mode](https://www.metatrader5.com/en/terminal/help/start_advanced/start) with automated trading and DLL imports disabled in its startup configuration. Verify both settings in the terminal before signing in. Closing MT5 while supervised can restart the desktop. Stop the desktop service in Dokploy to deliberately turn it off.

In the VPS desktop use **File → Login to Trade Account** and sign in directly to a separate demo account, preferably with investor access. [Configure the read-only publisher](terminal/README.md) on the exact symbol. Its compiled file was already copied into the portable Experts directory. Verify that the terminal is actually a demo, the publisher is running and only the monitor HTTPS origin is allowed. The desktop is a general MT5 installation. Its configuration does not prevent an operator from changing settings. Never provide a real login or trading password for this test.

## 6. Check recovery and roll back independently

- Verify prices, currency, positions and updates in MT5 and on the phone. Disconnect the SSH tunnel and turn the laptop off. Check the mobile dashboard again after a few minutes. The intended result is that fresh snapshots continue while the market is open.
- Check the existing apps during a normal load cycle. Test a restart of the desktop service alone. MT5 [treats custom startup configurations as read-only](https://www.metatrader5.com/en/terminal/help/start_advanced/start). Check that the demo login, allowed HTTPS origin and attached publisher all resume, and that Algo Trading remains off. If any setting is lost, reapply it privately and treat the setup as requiring manual recovery. Do not embed credentials in the startup file.
- The desktop health check covers the graphical session only. A disconnected broker, frozen process or missing publisher can still leave a healthy container. The monitor shows stale and unchanged quote warnings. No alerting service is included.
- If another app slows down, memory is exhausted or MT5 fails to reconnect, stop the new desktop project in Dokploy first. Stop the new dashboard separately if necessary. Preserve the named volume privately while troubleshooting. Avoid global Docker cleanup, volume deletion or restarting the VPS. Container log caps do not bound the size of MT5's own history and logs inside its volume.

**Verification limits.** The Docker image and Wine setup require a real Linux pilot. MetaQuotes [documents Wine on Linux](https://www.metatrader5.com/en/terminal/help/start_advanced/install_linux). That does not certify this custom image or a particular broker installer. Nothing here runs the Bear strategy or sends orders. Automated execution remains a separate development and demo validation task.
