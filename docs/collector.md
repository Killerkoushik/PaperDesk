# Offline market recorder

Run from the project root with Python 3.12. Use a fresh directory for each run.

```sh
work=$(mktemp -d)
python3 -B -m campaign.offline_market "$work/books" --minutes 12 --history-days 585
python3 -B -m campaign.offline_market "$work/books" --verify
python3 -B -m campaign.offline_market "$work/faults" --minutes 12 --faults
python3 -B -m unittest -v tests.test_market_offline
```

Keep the printed manifest SHA-256 outside the recorder's control. Add `--expected HASH` to the verification command to detect replacement of the entire archive. A matching locally stored manifest alone cannot establish independent custody.

## Data and timing

The runner sends no requests. Every price, clock report, tariff, transport and delay is synthetic. The manifest sets eligibility to false. An archive cannot serve as evidence for actual trading or the official measurement. The original permission-gated network collector and ledger remain separate. No retry, latency, rate budget or clock behavior at the real venue has been certified.

The default first cutoff is 1 November 2026 at 00:00 UTC. Baseline dispatch is eight seconds before each minute with 0–50 ms deterministic jitter. Only valid baseline books through that cutoff count. Missing, late, rate-limited and breaker-blocked slots remain in the denominator. Bursts every five seconds from 23:59:30 to 00:02:30 UTC and optional five-second exposed-pair marks are separate. Report a 95% day only for 1,368 or more valid baseline samples in a complete 1,440-minute day. A six-minute rehearsal has no qualifying days.

The metadata fixture refreshes every 15 minutes. A change to the payload hash blocks books until a fresh operator-reviewed run. Each receipt carries wall and monotonic times and a simulated chrony tracking report. Requests run through the same uncertainty calculation as capture. Missing reports, stale reference updates and excessive uncertainty fail closed. A dedicated minute diagnostic logs the fixture clock separately. Host clock synchronization still requires independent review on the chosen machine.

Book quality includes executable ladder, tick, lot, event age, ordering, repeated snapshots, schema drift and current status checks. Insufficient simulated depth for ₹800 is recorded separately. The five-minute ticker and newly closed hourly candle are compared against the most recent valid midpoint using an illustrative 2% threshold. The ticker never drives a decision. Each hourly request covers the latest six closed hours. Incomplete pages retry after five seconds up to five minutes past close. Changed versions remain in the archive with revised event times and availability lag.

## Historical backfill

`--history-days 585` includes 220 warm-up days and 365 additional days. Use 950 for 220 plus 730, or up to 952 to accommodate leap days. The historical pages start just after the first UTC cutoff and progress backward in groups of up to 500 hourly bars. Provenance is `historical_candle`. A missing page lowers the historical count. No historical bar can repair an observed gap.

```python
from campaign.offline_market import START, daily, verify
from desk.engine import DAY

def check_backfill(root, expected):
    manifest = verify(root, expected)
    count = manifest['requested_history_days']
    bars = daily(root, historical=True, expected=expected)
    end = manifest['start']
    for pair, rows in bars.items():
        assert [r['event'] for r in rows] == list(range(end-(count-1)*DAY, end+1, DAY))
```

Use `daily(root, historical=False, cutoff=utc_ms)` for observed-stream simulation. Only complete 24-hour UTC days return, with the latest revision received by the given cutoff. The streams never merge.

## Failure and recovery boundaries

The deterministic event queue shares a rolling minute budget across market streams, including historical pages. Retryable transport, timeout, 429 and server failures back off exponentially with seeded jitter and two retries per job within its deadline. Retry-After accepts seconds and HTTP dates. A 429 blocks shared dispatch. Three consecutive failures on one endpoint open its breaker for at least 30 seconds. The next allowed request acts as a single probe. Clock diagnostics consume no venue allowance. `--faults` exercises throttling, a crossed ladder, a clock diagnostic outside tolerance, a 503 sequence and subsequent recovery. To supply other permitted local fixtures, inject `transport(job, utc_ms)` returning status integer, raw JSON text, elapsed milliseconds and optional Retry-After. Inject `clock(utc_ms)` returning chrony CSV. The engine serializes virtual events and does not simulate real filesystem contention.

Each UTC day closes gzip JSONL streams by endpoint and pair. Attempts share a single SHA-256 chain in receipt order. Skipped requests have `dispatched=false`. Daily manifests seal compressed bytes. The final root manifest publishes only after streams and daily manifests close. The reader checks segment and payload hashes, sequence, prior hash, receipt order, counts, inventory and supplied independent root before yielding data. A process interruption during writing leaves an incomplete archive. Preserve that failed run, then regenerate into a new directory. This offline simulator has no automatic continuation of an unsealed segment.

A twelve-minute clean run with 585 and 950 historical days produced continuous daily bars and 14,040 and 22,800 historical hours respectively for each of the three markets. Each profile retained 12 valid baseline observations per pair. These counts describe fixture tests only.
