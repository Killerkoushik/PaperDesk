# Phase 0.2 · Offline feed rehearsal

Open [PaperDesk.html](../../PaperDesk.html) and choose **Feeds**. Use **Simulate** to change the virtual clock and failure scenario. Select a market or a day in the coverage grid. The selected day changes the coverage readout. The chart stays on the scenario's last 60 minutes.

[Desktop](desktop.png) · [Mobile](mobile.png) · [Full test output](test-results.txt) · [Tested file fingerprints](tested.sha256)

## Scope

The fixture contains 129,600 scheduled one-minute observations for BTC/INR, ETH/INR and SOL/INR during November 2026 UTC. Another 36 rows exercise the first 12 minutes of December. Every quote, timing report, fee and outage is generated. The dashboard uses a frozen virtual clock. The header clock shows the current UTC time.

The fixture adapter reconstructs book payloads and timing evidence from compressed JSON lines. It uses the campaign book parser, clock checks, rule and status checks, book validator and round-trip cost estimator. Rules and the status heartbeat are simulated. This path bypasses transport, the real collector journal and the ledger. It does not generate candles or paper trading decisions. Never submit this fixture as qualifying evidence.

The builder checks the archive hash and slot order. It writes a fresh SQLite database, then recomputes a logical digest from the committed samples and frames through a read-only connection. The dashboard consumes the resulting frozen JSON report. Its hash is pinned in dashboard/__main__.py. A local process that can fetch the page can read its fixture token. The token limits cross-origin reads and provides no user authentication. The standalone export embeds the same report and makes no requests.

## Checks

All 66 tests passed in 88.154 seconds in a clean temporary copy using local socket access. Rebuilding from the raw archive reproduced the same logical digest and byte-identical report. The worst BTC day had 1,368 valid minutes and met the minimum. ETH had 1,367 and SOL had 1,366 on their worst days. Their failures are intentional.

Browser checks at 1,440 and 375 pixels covered healthy, stale, outage, crossed book, clock drift, late quote, shallow depth and recovery. A stale price remains labeled. Invalid and offline states hide the current quote and ladder. History preserves gaps. Shallow depth retains a valid price but refuses the illustrated sizes. The local server denied the fixture request without its token, rejected POST and had no orders route. Stopping the temporary server cleared the Feeds panel and displayed OFFLINE.

The separate [collector check](collector_check.py) exercised the real scheduler and sealed journal with a virtual clock and fixture responses. All 16 attempts passed verification. Midpoints, spreads and validity matched the dashboard database for nine books across three markets and three minute cutoffs. The check covers a short healthy interval only.

## Reproduce

From the project root, choose a fresh output directory for every replay.

```sh
python3 -B -m dashboard.observed /tmp/desk-rebuild-02 --replay review/phase-0-2/fixture
PYTHONPATH=. python3 -B review/phase-0-2/collector_check.py
python3 -B -m unittest -v
python3 -B -m dashboard --export PaperDesk.html
```

For the optional served view, run `python3 -B -m dashboard` and open http://127.0.0.1:8765/#feeds. The served view checks the local report every five seconds. It clears the panel on failure. It cannot start collection.

## Remaining gates

Real clock quality, rate budget, end-to-end capture latency, cross-account access, recovery under sustained load, external data rights and the integrated soak remain open. This build does not authorize venue access, official measurement or trading.
