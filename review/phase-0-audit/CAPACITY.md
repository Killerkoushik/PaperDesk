# F8 capacity sample · 18 December 2026

**Open for host qualification.** All three synthetic log sizes passed SQLite integrity checks, deterministic replay, row count and final hash verification on restart and after copying a backup to a new directory. A 50,000-row sample spans less than 14 hours at one row per second. No annual log, host reboot or power failure was tested.

Run `python3 review/phase-0-audit/benchmark.py` from the project root. The script copies only Python and C sources from campaign and desk into a private temporary directory, then builds disposable synthetic SQLite files. This sample used Python 3.12.3, SQLite 3.45.1, ext4 under /tmp and campaign fingerprint `f4e105d07fcc19e7af6c47c1d92f11caf3e40c0d7e15252b95f7e5f77875f2a2`. Concurrent project edits may change the fingerprint on subsequent runs.

## Results

The first 120 on-disk Run.append transactions used synchronous FULL with DELETE journaling. End-to-end latency including processing and commit was **126 ms median, 463 ms P95, 620 ms P99 and 649 ms maximum**. These figures include any storage contention and do not isolate individual fsync calls. An earlier attempt to generate the entire log with synchronous disk writes was stopped because of its runtime. For the completed sample, additional rows used the same Run.append logic on a temporary in-memory database persisted via SQLite backup. Their write times are excluded.

| Rows | SQLite bytes | Restart, s | Backup copy, s | Restore copy, s | Restored restart, s |
|---:|---:|---:|---:|---:|---:|
| 120 | 90,112 | 0.136 | 0.002 | 0.0005 | 0.099 |
| 10,000 | 6,172,672 | 1.999 | 0.009 | 0.003 | 0.559 |
| 50,000 | 30,810,112 | 7.357 | 0.031 | 0.012 | 2.530 |

Each restart uses a fresh process, including imports, commitment validation, log integrity checks and full replay. Advisory file cache eviction was requested, so physical cold reads are unproven. Each timing is a single observation. Backup and restore were closed-file copies of the log and commitment on the same filesystem, with no independent device, encryption or forced flush. Copy timings cannot establish durable backup speed.

The fixture uses four simulated portfolios, one tick per second, three small books per minute, and rules and status every 15 minutes. It excludes active exposure, full-depth feeds, raw capture, news, repeated daily decisions and continuous I/O from other services.

## Decision

At the observed average of about 616 bytes per row, a simple linear storage scenario gives about 19.4 GB for 365 days at one row per second before warm-up, backups and other data. This is an estimate. Avoid projecting restart latency from this small sample. Test 30, 365 and 730 days plus warm-up on the intended host, including realistic concurrent capture, active positions and degraded disk conditions. Repeat process kill, actual cold boot, independent backup restore and hash checks. Measure watchdog gaps and compare end-to-end recovery against the proposed two-minute restart and ten-minute reboot limits. If full replay fails those limits, evaluate verified checkpoints with an independent full replay audit before relying on faster startup.
