# PulseWatch

PulseWatch checks the health of a Python API and distinguishes an application outage from a monitoring failure. A [Python drill](lab.py) stops the local [OpsPulse](https://github.com/JasonOgelle/opspulse) container, verifies that Prometheus fires the right alert, then restarts the API and waits for the alert to clear.

**Both local drills passed.** During the outage, the HTTP probe failed while Prometheus could still collect results from Blackbox Exporter.

![Grafana shows OpsPulse back up after a failed health check. The red alert line rises during the outage and returns to zero at recovery.](evidence/grafana/03-recovered.webp)

*The green line tracks the health check. The red line tracks the firing alert. The API is healthy again, while the five-minute success rate still includes failed checks.*

[View both drill results and all six screenshots](evidence/drills.md) · [Inspect the alert rules](monitoring/alerts.yml) · [Read the CI workflow](.github/workflows/checks.yml)

## Run the drill

Use Python 3.11 or newer and Docker with Compose v2. I ran this on Ubuntu under WSL 2 with Docker Desktop. The first run downloads four public images. The lab runs locally without a cloud account, Kubernetes cluster or additional Python packages.

From the repository root, start the dashboard and wait for both readiness checks to pass.

```bash
python3 lab.py start
```

Open [Grafana](http://127.0.0.1:3300) and [Prometheus alerts](http://127.0.0.1:9095/alerts). Leave the dashboard open while you run the drill.

```bash
python3 lab.py drill
cat evidence/latest.md
```

Only the OpsPulse container in this Compose project stops during the drill. The script restarts it in a `finally` block and checks both the HTTP response and alert state. Each successful run replaces `evidence/latest.md` with a report that includes UTC timestamps. The [recorded examples](evidence/drills.md) remain unchanged.

To start the stack and run the drill in one command, use `python3 lab.py demo`.

## How the checks work

Every five seconds, [Prometheus](monitoring/prometheus.yml) asks Blackbox Exporter to request `http://opspulse:8000/healthz` over the Compose network. The [probe](monitoring/blackbox.yml) expects HTTP 200 and a body containing the healthy status. Grafana reads the results from Prometheus. The [data source](grafana/provisioning/datasources/prometheus.yml) and [dashboard](grafana/dashboards/overview.json) load from files in this repository.

| Observation | `up` | `probe_success` | Alert after 15 seconds |
|---|---|---|---|
| The exporter responds and the API passes | 1 | 1 | None |
| The exporter responds and the API fails | 1 | 0 | `OpsPulseDown` |
| Prometheus cannot scrape the exporter | 0 | Unavailable or stale | `ProbeUnavailable` |

The [rules](monitoring/alerts.yml) require a sustained failure. A single failed probe is insufficient to fire the alert. The live drill tests the API outage. A separate synthetic test covers loss of the exporter. Prometheus displays alerts locally. This lab does not send external notifications.

## Verify the configuration

```bash
python3 -m unittest discover -s tests -v
python3 lab.py test
```

The [Python suite](tests/test_drill.py) checks a live HTTP endpoint, the dashboard definition and the drill's recovery logic. The second command uses the Prometheus image's `promtool` to validate the configuration and [test the rules](monitoring/alerts.test.yml) with synthetic time series. The [GitHub Actions workflow](.github/workflows/checks.yml) is configured to run both suites and a Docker drill, then add the measurements to its job summary.

## Troubleshoot

- **API down** — Check `docker compose logs --tail=20 opspulse` and `curl -i http://127.0.0.1:8782/healthz`. Run `python3 lab.py start` to restore the stack.
- **Probe missing** — Open [Prometheus targets](http://127.0.0.1:9095/targets) and run `docker compose logs --tail=20 blackbox`. Check the target's service name and internal port.
- **Empty dashboard** — Wait for two scrapes. Check `docker compose ps`, then [open the provisioned dashboard](http://127.0.0.1:3300/d/pulsewatch/opspulse). Review `docker compose logs --tail=20 grafana` if necessary.

## Scope and cleanup

The [bundled API](opspulse/app.py) is a snapshot of [my OpsPulse project](https://github.com/JasonOgelle/opspulse/blob/main/app.py) with synthetic data. Its Git blob begins with `8e0e694`. The lab leaves the original repository and any existing Kubernetes deployment untouched.

Published ports bind to the laptop's loopback interface. Grafana provides local read-only viewer access. The script generates a random local admin password in an ignored `.env` file. Keep that file private.

Use `python3 lab.py stop` to stop the containers. To remove the containers and network while preserving named volumes and reports, run `docker compose down`. Prometheus is configured to retain approximately one day of metrics.

**Author** · [Ogelle Jason Onyi Otega](https://github.com/JasonOgelle)
