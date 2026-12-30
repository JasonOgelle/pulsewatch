"""Run a local alert drill. No pip packages or cloud account required."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler

ROOT = Path(__file__).resolve().parent
PROM = "http://127.0.0.1:9095"
GRAFANA = "http://127.0.0.1:3300"
API = "http://127.0.0.1:8782/healthz"
HTTP = build_opener(ProxyHandler({}))
REPORT = ROOT / "evidence" / "latest.md"
JOB = '{job="opspulse"}'


def compose(*args):
    subprocess.run(["docker", "compose", *args], check=True, cwd=ROOT)


def initialize():
    env = ROOT / ".env"
    if not env.exists():
        with os.fdopen(os.open(env, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
            f.write("PW_ADMIN_PASSWORD=" + secrets.token_hex(24) + "\n")


def get(url):
    with HTTP.open(url, timeout=3) as response:
        return json.load(response)


def metric(name):
    query = urlencode({"query": name + JOB})
    samples = get(PROM + "/api/v1/query?" + query)["data"]["result"]
    return float(samples[0]["value"][1]) if len(samples) == 1 else None


def state():
    rules = get(PROM + "/api/v1/rules?type=alert")["data"]["groups"]
    alerts = {r["name"]: r["state"] for group in rules for r in group["rules"]}
    return (metric("up"), metric("probe_success"), alerts.get("OpsPulseDown"),
            alerts.get("ProbeUnavailable"))


def dashboard_ready():
    if get(GRAFANA + "/api/health").get("database") != "ok":
        return False
    for path in ("/api/dashboards/uid/pulsewatch",
                 "/apis/dashboard.grafana.app/v1/namespaces/default/dashboards/pulsewatch"):
        try:
            data = get(GRAFANA + path)
            if data.get("dashboard", {}).get("uid") == "pulsewatch" or data.get("metadata", {}).get("name") == "pulsewatch":
                return True
        except OSError:
            continue
    return False


def healthy():
    return (get(API).get("status") == "healthy"
            and state() == (1, 1, "inactive", "inactive"))


def wait_for(label, test, timeout=90):
    print(label + " ...", flush=True)
    until = time.monotonic() + timeout
    last = "condition not met"
    while time.monotonic() < until:
        try:
            if test():
                print("PASS  " + label, flush=True)
                return
            last = "condition not met"
        except (OSError, ValueError, KeyError) as exc:
            last = str(exc)
        time.sleep(1)
    raise RuntimeError(f"{label} timed out ({last}). Check docker compose ps and docker compose logs --tail=30.")


def start():
    compose("up", "-d")
    wait_for("OpsPulse healthy and Prometheus collecting probes", healthy, 120)
    wait_for("Grafana dashboard loaded", dashboard_ready, 120)
    print("Dashboard  " + GRAFANA + "\nAlerts     " + PROM + "/alerts", flush=True)


def test_rules():
    tool = ("run", "--rm", "--no-deps", "--entrypoint", "/bin/promtool",
            "--workdir", "/etc/prometheus", "prometheus")
    compose(*tool, "check", "config", "prometheus.yml")
    compose(*tool, "test", "rules", "alerts.test.yml")


def drill():
    wait_for("Healthy baseline", healthy, 35)
    lines = [
        "# PulseWatch outage drill", "",
        "Local Docker Compose run against the bundled OpsPulse copy. Times are in UTC.",
        "", "| Observation | UTC | Seconds since baseline | up | probe_success | OpsPulseDown |",
        "|---|---|---:|---:|---:|---|",
    ]
    t0 = time.monotonic()

    def record(label, probe, alert):
        elapsed = time.monotonic() - t0
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        lines.append(f"| {label} | {now} | {elapsed:.1f} | 1 | {probe} | {alert} |")
        print(f"{elapsed:5.1f}s  {label}", flush=True)

    record("Healthy", 1, "inactive")
    time.sleep(6)  # Capture another healthy sample on the graph.
    print("Stopping only the PulseWatch copy of OpsPulse.", flush=True)
    try:
        compose("stop", "-t", "2", "opspulse")
        wait_for("Probe fails while exporter stays reachable",
                 lambda: state() in [(1, 0, s, "inactive") for s in ("inactive", "pending", "firing")], 45)
        wait_for("OpsPulseDown firing", lambda: state() == (1, 0, "firing", "inactive"), 60)
        record("Alert observed", 0, "firing")
        print("Leaving the alert visible for 10 seconds.", flush=True)
        time.sleep(10)
    finally:
        print("Restarting OpsPulse ...", flush=True)
        compose("start", "opspulse")
    wait_for("HTTP healthy and alert cleared", healthy, 60)
    record("Recovered", 1, "inactive")
    lines.extend(["", "The exporter stayed reachable at each recorded checkpoint. "
                  "Times include polling, scrape and rule evaluation delays, and a deliberate "
                  "10-second pause while the alert was firing.", ""])
    REPORT.parent.mkdir(exist_ok=True)
    temp = REPORT.with_suffix(".tmp")
    temp.write_text("\n".join(lines), encoding="utf-8")
    temp.replace(REPORT)
    print("PASS  Drill complete. Saved evidence/latest.md", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "test", "drill", "demo", "stop"])
    action = parser.parse_args().action
    initialize()
    if action == "test":
        test_rules()
    if action in ("start", "demo"):
        start()
    if action in ("drill", "demo"):
        drill()
    if action == "stop":
        compose("stop", "-t", "5")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Interrupted. Run python3 lab.py start to restore the full stack.")
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"ERROR  {error}")
