# Paper desk v3.3 · Local paper research

The offline service and the campaign software implement separate parts of the [v3.3 design](docs/superpowers/specs/2026-12-17-paper-desk-v3.3-design.md). Neither can place a real order. The default run uses only synthetic fixtures and needs no network connection or credentials.

## R2 offline integration

Open [PaperDesk.html](PaperDesk.html) and choose **News** for the event study and feed-health rehearsal. The optional [updating synthetic dashboard](docs/observed.md) uses a read-only SQLite view. See [market collection](docs/collector.md), [news analysis](docs/news.md), [alerts and backups](docs/operations.md) and the [release report](review/phase-0-4/REPORT.md). No external notification or data source is enabled by default. Encrypted backups and their tests require Python cryptography.

## Offline feed rehearsal

Open [PaperDesk.html](PaperDesk.html) and choose **Feeds** to inspect the three synthetic INR books, compare 30 days of coverage and simulate eight feed conditions. The rehearsal is isolated from the paper ledger. See the [verification report and rebuild instructions](review/phase-0-2/REPORT.md).

## Visual dashboard

Open [PaperDesk.html](PaperDesk.html) directly for an offline replay, or start the read-only dashboard from this directory.

```sh
python3 -m dashboard
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). The default view shows the end of the saved 184-day synthetic campaign, ETH/INR and the mean-reversion reference. Press Play to start from day one, drag the timeline to inspect a day, or choose a different market, range and reference strategy. B and S mark simulated entry and exit bars. Selecting a market changes the chart while the portfolio still covers all three markets. Research shows the final campaign results independently of the timeline.

The pulse button in the top right opens the separate local service monitor. The server requests only `status` from the offline desk socket every three seconds while the page is open. If the desk uses a different home, pass `--home PATH`. Disconnection leaves replay available. The standalone HTML has no socket connection. Regenerate it after changing dashboard files with `python3 -m dashboard --export PaperDesk.html`. No dashboard control submits trades or changes halts.

## Campaign software

See the [campaign guide](docs/campaign.md) for collection, measurement, historical replay, selection, power, calibration, validation, forward monitoring and the optional GPT experiment. Use Linux with Python 3.12 and GCC with OpenMP for nested power estimates.

```sh
python3 -m campaign.check /tmp/desk-trial-01
python3 -m campaign audit /tmp/desk-trial-01/observation
```

The [saved synthetic run](review/synthetic-v33/REPORT.md) is a reproducible engineering example. The synthetic decisions carry no financial inference. Actual approval, collection, calibration and observation remain gated. No live service is started by either example.

## Offline service

The original Stage 1 service uses only Python and SQLite. The rest of this page describes that service.

## Try the replay

```sh
python3 -m desk demo
python3 -m unittest -v
```

The demo uses a temporary directory. It generates original synthetic data, processes the inputs, verifies a SQLite backup by replay and prints JSON. The active ₹2,000 allocation stays in cash. All results below come from **isolated simulations**. Decimal values are printed as strings.

| Scenario | Starting cash | Final spendable cash | Fees paid | Withheld |
|---|---:|---:|---:|---:|
| Primary simulation | 2000 | 1984.72166219 | 1.53554581 | 0 |
| Scaling replay | 1000 | 992.36583109 | 0.76777291 | 0 |
| Separate reserve scenario | 2000 | 1983.48906615 | 1.53554581 | 1.23259604 |

A scripted BTC/INR intent follows 220 complete synthetic daily bars. The first quote is too early. The second walks two ask levels. Another intent is refused while occupied. A price gap triggers a stop, a timed exit also arrives, and one sale fills on the next eligible bid ladder. The reserve remains part of equity. The 30% illustrative winning-trade charge and 1% withholding are unverified scenarios. No costs or venue terms here are observations.

## Persistent service

From the project directory, in a terminal owned by the operator, run

```sh
python3 -m desk init
python3 -m desk serve --play
```

Initialization requires a new directory and optionally sets a local passphrase for manual resume. Use a unique passphrase of at least 12 characters. Leaving it blank or initializing without a terminal disables resume for that run. The service uses a private Linux Unix-domain socket and checks the peer UID. It remains available after playback finishes. Omit `--play` for manual stepping. The service console accepts uppercase `NEXT`, `SNAPSHOT`, `RESUME` and `QUIT`. Automatic playback advances one input per second of wall time. The recorded timestamps alone determine simulated time.

In a second terminal run any of

```sh
python3 -m desk status
python3 -m desk evidence
python3 -m desk replay
python3 -m desk research
python3 -m desk pause
```

- **status** shows simulation balances, holds, refusals and blocked stages.
- **evidence** returns the event trail, trade attribution, sources, poll outcomes and research queue. External text is inert.
- **replay** verifies the source hashes, input journal and every canonical state transition without advancing execution.
- **research** requests a fixture hypothesis for available fresh marks. The critic, directional prediction and benchmark are deliberately simple test fixtures. Evidence gaps remain unknown.
- **pause** invalidates outstanding entries. Monitoring and exits continue. The socket rejects **resume**. Only the operator can enter `RESUME` at the service terminal with the passphrase after reconciliation and a healthy snapshot. A daily pause or retirement cannot be cleared this way.

For a restart exercise, omit `--play`, pause before the first input, quit and restart the same directory with `--play`. Inspect the refusal in evidence. Restart cancels pending entries and treats open exposure as a protection gap, requiring liquidation even after a rebound. Playback never rewinds a completed run. To start a separate experiment pass `--home PATH` to each command.

## Recovery and evidence

The collector writes exclusive read-only files under `.desk/raw`. The manifest binds their names and SHA-256 hashes. The run pins source code, Python and SQLite versions, fixture manifest and operator verifier. Keep the original code and environment with each run. Code edits deliberately prevent reopening an older run with different logic.

The writer locks the configuration, records a durable input before committing all books and reasons in one SQLite transaction, and verifies the entire chain on startup. An interrupted final input can be reapplied once. A hash mismatch or missing database blocks startup. The file permissions and checksums detect accidental changes. They cannot protect against a malicious process with the same OS identity rewriting the program and all evidence.

Save a verified snapshot with `SNAPSHOT` on the console. Automatic playback also saves one at completion. Keep the **whole run directory**, including all later journal entries, together in a trusted backup. With the original service stopped, restore into a fresh directory using

```sh
python3 -m desk restore --to /tmp/desk-recovered
python3 -m desk --home /tmp/desk-recovered serve
```

Recovery verifies the snapshot, replays later journal entries, applies restart controls and pauses the recovered copy. The original directory is untouched. Recovery cannot reconstruct inputs missing from both the snapshot and the journal.

## Offline service scope and limits

- Only built-in fixtures are enabled. The toy tariff uses INR fees rounded up to a synthetic fee step. Unsupported fee currencies fail closed. The demonstration uses a synthetic cost band and a single pair. It cannot certify other pairs or venue behavior.
- The watchdog runs on recorded timestamps and explicit gap events. There is no real-time collector, continuous wall-clock protection, live status polling or venue permission claim. Only full snapshots are supported. A real feed needs independently verified timestamps, clock monitoring, capture quality and venue terms.
- Intelligence is a local demonstration of deduplication, conflicts and scoring. It cannot authorize trades. No hypothesis search, real financial conclusion, power study, eligibility record or forward run has been initiated. The paid API budget is zero and the offline service has no outbound client.
- Stage 2 needs separate approval, verified rights, fees, rules, history and a prospective measurement interval. Later-stage commands and their operating limits are covered in the campaign guide. There is no private endpoint, wallet or real-money mode.
- The implementation is original. The [PumpGrok review](review/PumpGrok.md) informed the replay and single-writer design. No upstream code was copied.
