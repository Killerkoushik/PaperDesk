# Offline monitoring, alerts and recovery

All commands here use Linux and Python 3.12. Run them from the project root with a private working directory. The ZIP does not start any process. The sample systemd units are opt-in templates. No accounts, exchange connection, new host settings or real notifications are needed to rehearse.

## Two offline workflows

For a deterministic campaign with retry, circuit breakers, historical paging, a sealed archive, rebuild, a notification drill and a same-device restore, use a new folder.

```sh
python3 -B -m operations.rehearse runs/rehearsal-01 --history-days 585
python3 -B -m operations.faults
```

The first command writes `data/archive`, `data/observed.db`, `data/news`, `news-demo`, `receipts`, backup data and a report. The short aligned market and news replay leaves insufficient outcome windows incomplete. The separate generated 100-day example demonstrates complete control comparisons. See [collector](collector.md) and [news](news.md). Store market and backup checksums separately from the data for independent verification.

For a continuously updating local dashboard use these commands in separate foreground terminals. Stop each with Ctrl+C. The optional templates in `deploy/offline` use the same worker and local receiver. They assume the installation is at `%h/PaperDesk` and use the directory below. They are independent of the older network capture templates. Do not enable network capture for a rehearsal.

```sh
python3 -B -m operations.runtime supervise "$HOME/.local/state/paperdesk/stream"
python3 -B -m operations.notify "$HOME/.local/state/paperdesk/stream"
python3 -B -m dashboard --observed "$HOME/.local/state/paperdesk/stream/observed.db"
```

Visit [Feeds](http://127.0.0.1:8765/#feeds). The worker generates synthetic ticks using a local clock and illustrative tracking reports. For a single update use `once` in place of `supervise`. The initial update is immediate. Subsequent updates target the final eight seconds of a UTC minute. Missing samples stay missing. Use a fresh data directory, separate from the deterministic campaign and all ledgers. The stream demonstrates refreshing and aging data. Transport failures and retry timing are exercised by the deterministic workflow. News is a separate, fixed replay loaded when the page is generated. See [dashboard modes](observed.md).

Each stream batch is flushed and linked into the raw directory before the projection commits. Startup verifies order and hashes and replays pending rows. A conflicting row, broken chain or missing batch fails closed. Preserve failed data for inspection. An attacker able to replace the entire stream and projection can also replace the local evidence. Retain independent backup anchors.

## Clock and service health

`python3 -B -m operations.clockcheck` requests a local chrony tracking report. A nonzero exit means no acceptable sample. No time setting or network call is attempted. The result never authorizes measurement. Check the time source and permissions separately. The stream checks elapsed time against monotonic time and raises an incident on a discrepancy over 250 ms. Its fixture evidence is independent of the host probe.

The worker polls at five-second intervals. Free disk at 20% triggers a warning and at 10% halts new sampling. A separate supervisor watches persisted progress. A 35-second hang triggers a child kill and restart. Consecutive failures back off from two seconds, capped at 30 seconds with five retry attempts. The systemd template also limits restart bursts and memory. Test startup on representative archives because the entire chain is replayed. Startup or backup delays can exceed this watchdog budget. Test the timers under load. The separate dispatcher raises a critical incident after 90 seconds without a worker heartbeat. Under complete disk exhaustion the local queue can fail, which requires an independent heartbeat receiver.

## Notification delivery

The default dispatcher writes local JSON receipts. It never contacts a phone or webhook. Alert changes and recovery transitions go into a durable SQLite outbox. Failures are retried with delays of 5 to 300 seconds. Heartbeats carry only an OK flag and a counter. A pending heartbeat expires after 60 seconds. Alerts carry a fixed code, severity, state and UTC timestamp. Receivers should deduplicate retries using the Idempotency-Key header. Delayed delivery can reorder messages, so use event timestamps. The supplied templates restrict sockets to AF_UNIX.

An optional HTTPS adapter requires an approved, private owner-only JSON configuration with two fields, `alert` and `heartbeat`, containing fixed HTTPS relay URLs. Both `--gateway FILE` and `--allow-external` must be given to the dispatcher. The gateway is responsible for phone delivery and independent missing-heartbeat detection. Never place credentials or private data in these URLs. Redirects are rejected. Use a distinct environment for real dispatch and never forward a rehearsal queue. No gateway or phone was configured by this build.

## Backup generations

The nightly, weekly and drill timers use UTC. The maintenance command expects an existing mount on a different filesystem. Verify physical independence separately. Weekly encryption uses the Python cryptography package's Fernet implementation. Keep a private Fernet key file outside the backed-up tree and backup volume. The sample path is `%h/.config/paperdesk/backup.key`. Losing it makes the encrypted backup unusable. Never store that file in Git. No persistent key was created here.

Each generation includes a manifest over content-addressed chunks. SQLite files are copied via the SQLite backup API, including committed WAL data. A plaintext SHA-256 anchor of the stored manifest is independently recorded next to the data directory. Backup jobs verify a restore before reporting success. The monthly drill checks the latest weekly generation. No pruning or automatic overwrite occurs. Attach the encrypted volume for the scheduled job or drill and take it offline afterwards. Monitor retention and free space on both disks.

For an isolated rehearsal on a single filesystem, create a dedicated target directory, then use:

```sh
mkdir -p runs/example-volume
python3 -B -m operations.maintenance nightly runs/rehearsal-01/data runs/example-volume --rehearsal
```

Use `python3 -B -m operations.backup restore GENERATION NEW_DIRECTORY --anchor SHA256` with an independent digest. Add `--key FILE` for encrypted data. Do not point this tool at a project, home directory or arbitrary running service. It copies ordinary files under the specified data tree. Use a closed dataset or the coordinated stream worker. Keep secrets and symlinks out. Review integrity before switching to restored data.
