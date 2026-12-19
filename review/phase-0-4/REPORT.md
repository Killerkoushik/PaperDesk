# Offline integration R2 · 19 December 2026

**Decision — offline testing only.** All exchange and news inputs were generated. No services were installed, no external alerts were sent, and no host settings were changed. The normal dashboard remains stopped.

## What changed

| Area | Evidence | Remaining limits |
|---|---|---|
| [Market recorder](../../docs/collector.md) | 585 historical days per market, 14,040 closed hourly bars each. A separate 950-day exercise produced 22,800 per market. The recorder verifies gzip segments, ordered hashes, receipts, rule versions and manifests. | The retry engine, backfill and circuit breakers use fixture transport. This does not qualify a real endpoint or grant data rights. |
| Timing | Clock reports exercise a 250 ms maximum uncertainty. The separate local probe reported [unverified](clock.json). | The host lacks the required chrony tracking facility. The probe does not change time settings. |
| [Observed store](../../docs/observed.md) | Original, rebuilt and restored SQLite projections agreed. The twelve-minute fault run recorded 10 valid UTC slots for BTC and 11 each for ETH and SOL. | Injected misses were retained. Backfill, bursts and retries never earn substitute coverage. This is not a qualifying 30-day campaign. |
| [News](../../docs/news.md) | The short archive yielded seven pending and two incomplete studies. The separate 100-day fixture had two complete studies using 20 matched controls each. | The 72 classifier examples reuse 24 templates. No real-world accuracy estimate is established. The research veto has no authority over the primary ledger. |
| [Recovery and delivery](../../docs/operations.md) | A disposable stream worker was killed and recovered in 5.648 seconds. All seven records survived with no duplicate slots. A separate drill produced 15 local notifications across four incident categories. | A simulated receiver and mocked HTTPS client test the delivery contract. A real gateway, phone delivery and independent host-loss detection remain unverified. |
| Backup | The rehearsal restored SQLite, market archives and news reports from a separate local directory. Nightly copy, encrypted weekly generation and monthly restore templates are supplied. | The test used the same storage device. A physical second drive, offline media custody, key recovery, power loss and host reboot remain untested. |

## Dashboard checks

The normal server on 8765 stayed off. A temporary loopback browser test exercised market charts, news filters, a 40-minute feed silence and API disconnection at desktop and mobile sizes. The UI withheld quotes on disconnect and reported unknown news for affected markets. The standalone file supports fixed scenarios. The updating market view needs a running offline worker and a local dashboard server.

[Desktop stream](desk-build-stream1440.png) · [Mobile stream](desk-build-stream375.png) · [Desktop news](desk-build-news1440.png) · [Mobile news](desk-build-news375.png)

## Repeat the checks

Run these commands from the project root. The recovery command stops only the temporary worker that it creates.

```sh
python3 -B -m operations.rehearse runs/rehearsal-r2
python3 -B -m operations.faults
python3 -B -m operations.recovery
python3 -B -m unittest -v
```

The ZIP includes all test logs and campaign evidence under verification. A live deployment would still require independent clock, storage, permissions, notification and data-rights checks, an integrated reliability soak and a separate owner decision.

## Release verification

All 91 tests passed in 125.530 seconds. The synthetic campaign resumed from its saved calculation cache after an interruption. It screened 144 candidates and selected none. All four books stayed at R1 with zero trades in the deliberately incomplete replay.
