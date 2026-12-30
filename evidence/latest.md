# PulseWatch outage drill

Local Docker Compose run against the bundled OpsPulse copy. Times are in UTC.

| Observation | UTC | Seconds since baseline | up | probe_success | OpsPulseDown |
|---|---|---:|---:|---:|---|
| Healthy | 2026-12-30 09:09:53 | 0.0 | 1 | 1 | inactive |
| Alert observed | 2026-12-30 09:10:27 | 33.9 | 1 | 0 | firing |
| Recovered | 2026-12-30 09:10:42 | 48.9 | 1 | 1 | inactive |

The exporter stayed reachable at each recorded checkpoint. Times include polling, scrape and rule evaluation delays, and a deliberate 10-second pause while the alert was firing.
