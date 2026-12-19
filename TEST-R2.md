# Paper Desk v3.3 R2 testing guide

Use this guide on the Linux machine containing the project. All prices, books, historical bars, news, faults and clock reports in the simulation are generated. The separate host clock probe reads the machine's actual status. No exchange keys, internet access, administrator privileges or service installation are required. Keep the machine awake for the timed tests.

## 1. Inspect the dashboard first

Open [PaperDesk.html](PaperDesk.html) in a browser. For an exact release check, repeat this step with the extracted file printed at the end of step 2. A file opened directly works while the server is stopped.

Select **Feeds**, then **BTC/INR**. Use the **Simulate** dropdown. Check each row before moving on.

| Scenario | Expected BTC result |
|---|---|
| Healthy | FRESH, bid and ask ladder, costs for ₹200, ₹400 and ₹800 |
| Stale | STALE, depth and costs withheld |
| Outage | OFFLINE, no usable quote |
| Crossed book | INVALID, bid meets or exceeds ask |
| Clock drift | INVALID, clock uncertainty exceeds 250 ms |
| Late quote | INVALID, quote exceeds the 10-second age limit |
| Shallow depth | FRESH, costs show insufficient depth |
| Recovered | FRESH, ladder and costs available again |

Switch between BTC, ETH and SOL. Change **Midpoint** to **Spread**. Click a coverage cell and check the selected market and day. Red bands mark missing or rejected samples. A fixed virtual time is expected here.

Select **News**. Try the asset filters in **Event register**, then use the event study dropdown to compare Complete and Pending entries. A complete study uses 20 matched controls. Click **40 min silence**. Affected markets should become UNKNOWN while a material block remains blocked. Historical outcomes should stay fixed. Switch back to **Snapshot**. Monitor, Research and Ledger use a separate saved campaign.

## 2. Run an independent copy of the release

Open a Bash terminal. The commands below use the helper in the project alongside the original ZIP. The helper was added after R2 and is outside the ZIP. It creates a private folder inside dist for each run and prints its path. It leaves all evidence there. Run only one test session at a time.

```bash
cd "/home/xforce/Desktop/Treding Bot"
python3 --version
python3 -c 'import sqlite3, cryptography; print(sqlite3.sqlite_version, cryptography.__version__)'
gcc --version
bash tools/test-r2.sh --full
```

The reference environment uses Python 3.12.3, cryptography 41.0.7 and GCC with OpenMP. The suite needs local Unix sockets. Allow several minutes. Some checks produce no progress output while running. For a shorter integration pass omit `--full`. This skips the 91-test suite. Neither mode starts the dashboard server.

Look for **Offline integration checks passed** and, with the full option, **All 91 tests passed**. A host clock warning is reported separately. If a check stops early, read the first error and keep the printed test directory. Never reuse a partial extraction as a clean run.

The helper checks the release SHA-256, internal files, regenerated HTML, saved campaign replay, injected failures, worker restart, archive and news verification, backup restoration and SQLite integrity. It compares the two deterministic reports with the release references. Recovery times vary.

**Manual alternative for ZIP-only testing.** Skip this block if you used the helper. Put the ZIP and checksum together, then run the following from their directory. Check the hash against the value below before extraction. Run commands one at a time and stop on any unexpected error.

```bash
sha256sum -c PaperDesk-v3.3-offline-r2.zip.sha256
sha256sum PaperDesk-v3.3-offline-r2.zip
```

Expected SHA-256 is `b01f9d952f89cc6ccb5ed4d3c3bf139a52e5cf7976cf0f5a7d0a6945accfb1af`.

```bash
umask 077
work=$(mktemp -d)
python3 -B -m zipfile -e PaperDesk-v3.3-offline-r2.zip "$work"
cd "$work/PaperDesk"
pwd
sha256sum --quiet -c SHA256SUMS
python3 -B -m dashboard --export ../export.html
cmp PaperDesk.html ../export.html
python3 -B -m unittest -v
python3 -B -m campaign audit verification/campaign/observation
python3 -B -m operations.faults
python3 -B -m operations.recovery
python3 -B -m operations.rehearse ../run
python3 -B -m operations.clockcheck
```

The quiet hash check and cmp produce no output on success. The clock command returns exit code 1 for unverified status. The manual route prints results to the terminal. Continue with the next sections in the extracted PaperDesk folder.

## 3. Read and independently check the evidence

**After the helper finishes, copy its final cd command into the terminal.** Use that same command in every new terminal below. Confirm `pwd` ends in your test folder's PaperDesk directory. Paths starting with ../ refer to the test directory outside the extracted application.

```bash
cat ../run/report.json
cat verification/faults.json
ls ../run/receipts
```

The verification folder contains the shipped reference. With the helper, compare it with your own `../faults.json`, `../recovery.json`, `../audit.json`, `../clock.json` and `../tests.txt` (full mode only).

| Check | R2 acceptance criteria |
|---|---|
| Data source | synthetic, eligible false |
| History | 585 days, 14,040 hourly bars per market |
| Attempts | 262, including 429, 503, open circuit, crossed book and clock failures |
| Valid baseline minutes | BTC 10/12, ETH 11/12, SOL 11/12. An apparent 12/12 everywhere would hide faults |
| Reconstruction | rebuilt and restored both true |
| News | Short window has 7 Pending and 2 Incomplete. Long window has 7 Pending and 2 Complete |
| Alerts | 5 local notifications in the rehearsal. The separate fault drill has 15 across market, quality, clock and news, with zero external deliveries |
| Worker recovery | One restart within 120 seconds, after at least as large as prior, raw_verified true, duplicate_slots 0 |
| Campaign replay | Four R1 books, zero trades. Missing decision quotes and scheduled records are deliberate |
| Host clock | within_limit or unverified. Record unverified as an outstanding host issue even if the offline tests pass |

The recovery command kills only its disposable child process. Do not kill arbitrary Python processes.

### Verify raw data, rebuild SQLite and inspect coverage

Run once per fresh test directory. The rebuild prints a digest that should equal observed_digest in the run report.

```bash
anchor=$(cat ../run/market.sha256)
python3 -B -m campaign.offline_market ../run/data/archive --verify --expected "$anchor"
python3 -B -m dashboard.stream ../rebuilt.db --archive ../run/data/archive --expected "$anchor"
python3 -B - <<'PY'
import json, sqlite3
from pathlib import Path
print("Expected digest", json.loads(Path("../run/report.json").read_text())["observed_digest"])
for name in ("../run/data/observed.db", "../rebuilt.db"):
    db = sqlite3.connect("file:" + name + "?mode=ro", uri=True)
    print(name, db.execute("PRAGMA integrity_check").fetchall())
    print(db.execute("SELECT pair, count(*), count(DISTINCT slot) FROM quotes WHERE baseline GROUP BY pair ORDER BY pair").fetchall())
    db.close()
PY
```

Both databases should report ok. Each market's two counts must agree and match the coverage above. Compare logical digests, since SQLite files can have different physical layouts.

**Negative test.** Change one character of the expected digest in memory. This command should fail with `ValueError: independent root mismatch`. The archive remains untouched. Rerun the original verification with the correct anchor to confirm it passes.

```bash
bad=$(python3 -c 'import sys; s=sys.argv[1]; print(("1" if s[0]=="0" else "0")+s[1:])' "$anchor")
python3 -B -m campaign.offline_market ../run/data/archive --verify --expected "$bad"
```

### Verify news and restore to another directory

```bash
python3 -B -m campaign.news ../run/data/news --verify
python3 -B -m campaign.news ../run/news-demo --verify
python3 -B -m dashboard --news ../run/data/news --export ../short-news.html
python3 -B -m operations.backup restore ../run/backup ../manual-restore --anchor "$(cat ../run/backup.sha256)"
python3 -B -m campaign.news ../manual-restore/news --verify
python3 -B -m campaign.offline_market ../manual-restore/archive --verify --expected "$anchor"
```

Open ../short-news.html and inspect News. No event should be Complete. Compare its news hash with the restored news hash. The rich news demo has a different hash. The restored archive must match the original market anchor. This is a same-device recovery drill. Keep independent copies of real backup anchors and keys outside the data tree.

### Optional extended historical backfill

```bash
python3 -B -m campaign.offline_market ../extended --minutes 12 --history-days 950 > ../extended.txt
python3 -B -m campaign.offline_market ../extended --verify >> ../extended.txt
python3 -c 'import json; print(json.load(open("../extended/manifest.json"))["historical_hours"])'
```

Expect 22,800 hours for each of the three markets. The history is generated locally. It adds no observed coverage.

## 4. Test the updating dashboard and alerts

Use three terminal tabs. In each one, first run the same extracted-folder cd command from step 2. Keep each process running in the foreground. No sudo or systemd is needed.

**A — worker and supervisor**

```bash
python3 -B -m operations.runtime supervise ../stream
```

**B — local notification receiver**. Start after A creates ../stream/observed.db.

```bash
python3 -B -m operations.notify ../stream
```

**C — dashboard**

```bash
python3 -B -m dashboard --observed ../stream/observed.db --news ../run/news-demo
```

Wait for the server address to print. Visit [Feeds on this computer](http://127.0.0.1:8765/#feeds). Leave the browser tab active. The page polls about every three seconds. The worker generates its first tick immediately and targets the last eight seconds of each subsequent UTC minute. Watch for at least two minutes. A new stream has little history. Empty chart windows and low day coverage are expected. The news page is a fixed replay.

### Simulate downtime and recovery

1. Check that Feeds shows FRESH and read only. Note the latest receipt time. Switch markets and chart periods.
2. Press Ctrl+C in **A** to stop the entire supervisor. Leave B and C running. A traceback ending in KeyboardInterrupt can appear on manual shutdown.
3. After the last receipt ages past 90 seconds, expect STALE and withheld depth and costs. After five minutes expect OFFLINE and no current quote. Allow a polling interval. The separate heartbeat alarm uses the worker's last heartbeat.
4. In A inspect `ls -lt ../stream/receipts`, then rerun the A command with the same directory. Allow up to two minute boundaries for fresh data. Check that the missed minutes remain gaps and look for a local recovery receipt.
5. Stop **C** with Ctrl+C while Feeds is open. The open tab should show stream unavailable and hide quotes. A browser connection error on reload is expected now.
6. Restart C and reload the page to obtain the new session token. Confirm feeds return. Finish by pressing Ctrl+C in C, B and A. Close the browser tab. No background service has been installed.

## 5. Diagnose a failed check

| Symptom | What to check |
|---|---|
| Unable to connect | Check C is still running and has printed its address. Use 127.0.0.1 on the same machine. If the port is busy append `--port 8877` to C and use http://127.0.0.1:8877/#feeds |
| Simulate dropdown missing | The updating view uses SQLite. Open the extracted HTML file directly for the eight fixed scenarios |
| Static page never changes | Use A, B and C for updates. Only Feeds and service status poll |
| Unknown service health | Check the worker created health.sqlite next to observed.db. Confirm all terminals used the same folder |
| FileExistsError or lock error | Use a new run for archive, restore or rebuild. Keep only one supervisor and one dispatcher per stream |
| Module missing or compiler error | Check the extracted working directory, Python version, cryptography and GCC with OpenMP. The helper installs nothing |
| Clock tracking unavailable | Run `python3 -B -m operations.clockcheck` and, if installed, `chronyc tracking`. Record the actual result. Avoid changing system time to simulate faults |
| Hash mismatch or unexpected trade | Stop testing that copy. Save the error and compare with the original release hash. Never rewrite the expected checksum to get a pass |

Keep the test directory for comparison. Once all processes have stopped, remove only the disposable test folder through the file manager if you no longer need it. Preserve the release ZIP and checksum.

## Sign-off

Record the date, machine, release hash, automated test count, recovery seconds, clock state and any unexpected UI behavior. Save the test folder path and screenshots of the affected view. Mark the offline build passed only after the automated checks and both dashboard exercises succeed. Record the host clock separately. Real data rights and endpoints, external phone delivery, independent storage, reboot and power loss, and a sustained reliability run remain separate deployment checks.

Further reading in the extracted application — [operations](docs/operations.md), [collector](docs/collector.md), [news](docs/news.md), [stream](docs/observed.md) and [release report](review/phase-0-4/REPORT.md).
