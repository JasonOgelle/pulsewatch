# OpsPulse outage and recovery

[Back to PulseWatch](../README.md) · [Drill code](../lab.py) · [Prometheus rules](../monitoring/alerts.yml)

In two local Docker Compose drills, the API failed its HTTP check while the exporter remained reachable. Prometheus fired `OpsPulseDown`. The Python script then restarted the API and confirmed that the health check passed and the alert cleared.

## Recorded results

Each column measures elapsed time from the healthy baseline. Values come from the [terminal excerpts](#terminal-excerpts) below.

| Run | Alert observed | HTTP healthy and alert cleared | Result |
|---|---:|---:|---|
| 1 | 30.8 s | 46.4 s | Passed |
| 2 | 33.9 s | 48.9 s | Passed |

The drill collects another six seconds of healthy data before requesting a stop. Prometheus scrapes and evaluates rules every five seconds. The alert requires 15 seconds of sustained failure, and the drill holds it open for another ten seconds before restarting OpsPulse. These timings include those waits and the script's polling interval. The actual outage occupies only part of the drill.

## Dashboard evidence

Select a dashboard or timing trace to see the original screenshot. The dashboard uses the browser clock and shows a rolling five-minute window. The generated report in `evidence/latest.md` uses UTC.

| Stage | Service | Successful probes over 5 min | Current check | Probe collection | Screenshots |
|---|---|---:|---:|---|---|
| Healthy baseline | UP | 100.0% | 3.8 ms | OK | [Dashboard](grafana/01-healthy.webp) · [Timing](grafana/01-healthy-timing.webp) |
| During the outage | DOWN | 93.2% | No sample | OK | [Dashboard](grafana/02-down.webp) · [Timing](grafana/02-down-timing.webp) |
| After recovery | UP | 88.3% | 2.6 ms | OK | [Dashboard](grafana/03-recovered.webp) · [Timing](grafana/03-recovered-timing.webp) |

### Why was probe collection still OK?

Prometheus could collect a valid failure result. The exporter was reachable (`up = 1`), but its request to the API failed (`probe_success = 0`). The latency card only displays a value for a successful check. The duration graph still records the time spent on failed attempts.

### When did the alert fire?

The DOWN screenshot catches the failed health check before the red alert line rises. The chart below shows the later transition into the firing state and the subsequent recovery.

![The green health check falls first, the red alert rises later, then the alert clears as the health check recovers. Probe attempts take about 2.5 seconds during the outage.](grafana/03-recovered-timing.webp)

### Why did the success percentage fall after the service recovered?

The DOWN screenshot was taken partway through the outage. More probes failed before the restart. Those failures were still in the five-minute window when the first fresh successful check showed UP. As the failed probes leave the window, the percentage rises if new checks continue to pass.

## Terminal excerpts

The following lines come from the two runs of `python3 lab.py drill`. Docker progress messages and other intermediate lines are omitted.

**Run 1**

```text
  0.0s  Healthy
PASS  Probe fails while exporter stays reachable
PASS  OpsPulseDown firing
 30.8s  Alert observed
PASS  HTTP healthy and alert cleared
 46.4s  Recovered
PASS  Drill complete. Saved evidence/latest.md
```

**Run 2**

```text
  0.0s  Healthy
PASS  Probe fails while exporter stays reachable
PASS  OpsPulseDown firing
 33.9s  Alert observed
PASS  HTTP healthy and alert cleared
 48.9s  Recovered
PASS  Drill complete. Saved evidence/latest.md
```
