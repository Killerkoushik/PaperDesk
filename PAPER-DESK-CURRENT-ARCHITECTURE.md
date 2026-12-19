# Paper Desk | Current system architecture and implementation record

**19 December 2026 · Entire project through v3.3 offline R2 and subsequent workspace fixes**

Paper Desk is a local research and paper execution platform for BTC/INR, ETH/INR and SOL/INR. It tests whether a strategy can operate on ₹2,000 after execution costs, with a smaller ₹1,000 comparison and a research hurdle of 0.01% per day. These are experiment settings. The current evidence establishes offline engineering behavior. Profitability remains unproven.

## 1. How the system fits together

The repository contains several independently runnable paths. The three processes in the user's monitoring test run the synthetic stream, local notifications and dashboard. Paper execution and strategy selection have their own entry points.

```text
Scripted inputs → desk engine → journal + SQLite ledger → console / status
Synthetic history → campaign research → selection → independent validation
Frozen paper protocol + scheduled inputs → forward books → endpoint audit

Generated REST replies → offline recorder → sealed archive → SQLite rebuild
Synthetic minute worker → raw journal → observed.db → Feeds dashboard
                       ↘ health.sqlite → dispatcher → local receipts
Generated news + market observations → news.db → event studies → News snapshot
Saved synthetic campaign → Monitor / Research / Ledger replay

Policy-gated public GET adapter → capture journal → measurement / history tools
```

The public capture adapter has its own archive format and approval checks. The updating dashboard accepts synthetic records only. The dashboard's changing prices do not drive orders or the saved campaign.

## 2. Paper execution and accounting

| Component | Implemented behavior |
|---|---|
| Simulation engine | Decimal balances, order-book walks, conservative costs, lot rounding, stop-based sizing, entry expiry, exposure limits and persistent exit requests. Fills use a simplified full-size simulation. |
| Ledger | A single writer journals each input before committing SQLite transactions. Event hashes, configuration fingerprints, replay, snapshots and restoration support audit and recovery. |
| Restart controls | Pending entries expire or are cancelled. Open exposure after a protection gap triggers the simulator's exit controls. A restored ledger starts paused. |
| Operator interface | Local Unix socket and CLI expose status, evidence, research, replay and pause. Manual resume requires the operator console and an initialized passphrase. |
| Intelligence | Rule-based inputs record evidence, provenance, conflicts and vetoes. The separate optional model experiment accounts for request costs. The current decision path is deterministic. |

The execution engine has no real-order route. Its simulated accounting, cost and withholding assumptions still require independent verification. [Engine](desk/engine.py) · [Market calculations](desk/market.py) · [Ledger](desk/ledger.py) · [CLI](desk/__main__.py) · [Intelligence](desk/intel.py)

## 3. Campaign research and validation

1. **Registration and feasibility.** Freeze the rule set, history, assumptions, dates and seeds. Measure valid daily slots, depth, fees, rounding and entry and stop-sale feasibility. Compare base and stressed costs across ₹50, ₹75, ₹100, ₹150, ₹200, ₹400, ₹800 and risk-sized orders.
2. **Historical simulation.** Compute indicators on closed candles, simulate next-open execution, account for stop gaps and boundary exits, and compare three validation windows. Historical bars cannot establish past executable depth.
3. **Selection.** Screen a bounded strategy grammar with stress checks and matched random entries where applicable. The synthetic campaign screened 144 versions and selected zero finalists. Early rejection short-circuits later tests.
4. **Statistical testing.** Python coordinates a C/OpenMP bootstrap engine. The implementation assesses completion counts and statistical support over 365, 548 and 730 days. The synthetic planning floor was 548 days. An earlier positive control showed statistical support while selection rejected every candidate. Calibration remains open.
5. **Independent review.** Validation code recomputes evidence and checks eligibility. Templates define operator, collector, researcher, validator and execution roles. Cross-account isolation on the target host remains unverified.
6. **Forward paper service.** A frozen run maintains primary, scaling, withholding and news-veto books, scheduled marks, restart handling and one endpoint assessment. The deliberately incomplete replay kept all four books at R1, meaning insufficient evidence, with zero trades.

[Campaign guide](docs/campaign.md) · [Protocol](campaign/protocol.py) · [Calibration](campaign/calibration.py) · [Validator](campaign/validation.py) · [Forward service](campaign/forward.py) · [Monitor](campaign/monitor.py)

## 4. Market data and persistence

| Path | What runs today |
|---|---|
| Public capture | Policy checks precede fixed public GET routes for metadata, depth and hourly candles. The example policy denies collection. Venue permissions, schemas, timing, fees and limits remain unverified. |
| Accelerated rehearsal | Generated responses exercise minute scheduling, bursts, paging, latency, retries, rate limits, circuit breakers, rule changes, clock uncertainty, malformed books and candle revisions. |
| Raw evidence | Compressed segments, ordered hashes, day manifests and a retained root digest permit verification and replay. Independent custody of the digest is required to detect wholesale replacement. |
| Updating worker | The worker writes synthetic ticks to a durable journal before SQLite commit. On restart it checks the chain and replays pending records. It targets the last eight seconds of each UTC minute after initialization. |
| Observed projection | SQLite WAL stores attempts, rules, valid books, timing, estimated costs and candle versions. Receipt-time queries reconstruct what was available at a cutoff. Only unique valid baseline slots earn coverage. |

A complete UTC day contains 1,440 slots per market. The formal 95% threshold is 1,368. Backfilled bars, bursts and retries cannot replace missed baseline observations. Clock fixtures exercise a 250 ms bound. The host probe reported unavailable tracking and remains unverified.

[Capture](campaign/capture.py) · [Recorder](docs/collector.md) · [SQLite and replay](docs/observed.md) · [Clock checks](operations/clockcheck.py)

## 5. Dashboard and news

- **Monitor, Research and Ledger** display a saved 184-day synthetic campaign with timeline playback, candle charts, moving averages, equity, simulated trade markers, risk and ledger details.
- **Feeds** offers eight standalone scenarios or a served SQLite stream. The page polls every three seconds. Quotes stay fresh through 90 seconds, become stale through 300 seconds and disappear afterward. Depth and costs require fresh valid books. Views include hourly and daily bars, midpoint, spread, five-level depth, coverage and service health.
- **News** loads a verified report when the page is generated. The registry, synthetic poll receipts, normalization, revision tracking, origin deduplication, severity rules and veto lifecycle support a 40-minute silence exercise. Missing required sources can produce UNKNOWN. The research veto is isolated from the primary ledger.
- **Event studies** use a 49-point hourly window from −24 to +24 hours, midpoint returns, spread, depth and up to 20 matched historical controls. Short data leaves outcomes pending or incomplete. The classifier's 72 examples reuse 24 templates, limiting conclusions about real headlines.
- **Access** uses a loopback server, host checks, a per-session token for JSON routes and a content security policy. The browser reads /observed, /fixtures and /status. The standalone HTML works offline. The pulse view queries the separate desk service.

[Dashboard server](dashboard/__main__.py) · [Stream UI](dashboard/stream.js) · [News and outcomes](docs/news.md) · [Standalone dashboard](PaperDesk.html)

## 6. Operations, recovery and packaging

The supervisor checks worker progress, handles hangs and applies bounded restart delays. Free disk at 20% raises a warning and at 10% stops new sampling. A SQLite outbox tracks incidents, retries and recovery. The dispatcher detects a missing heartbeat after 90 seconds. Local receipts are the default. The opt-in HTTPS adapter has simulated delivery evidence only.

Backup tools use SQLite's backup API, content-addressed chunks, manifests and independently retained digests. Templates cover nightly copies, encrypted weekly generations and monthly restore drills. The verified restoration used the same device. Second-drive independence, offline key recovery, external phone alerts, host-loss detection, reboot and power-loss recovery remain open.

The build tool stages an allowlist, runs checks, creates a ZIP, verifies extracted checksums, regenerates HTML and audits the campaign. Linux, Python 3.12, SQLite, GCC/OpenMP, Node.js and Python cryptography cover the full build and test workflow.

[Operations guide](docs/operations.md) · [Service templates](deploy/offline/) · [Release builder](tools/build_offline.py) · [Test manual](TEST-R2.md)

## 7. Evidence from the actual project

| Check | Recorded result |
|---|---|
| Full suite | 91 tests passed in both the release run and the owner's extracted copy. |
| Backfill | 585 days yielded 14,040 hourly bars per market. A separate 950-day exercise yielded 22,800 per market. |
| Fault rehearsal | 262 attempts, 254 valid and eight rejected or blocked. BTC credited 10/12 baseline slots, ETH and SOL 11/12 each. |
| Reconstruction | The owner's independent SQLite rebuild matched the original logical digest. The manual restore recovered 31 files and both market and news hashes matched. |
| News | Short run had seven pending and two incomplete studies. Extended fixtures had seven pending and two complete studies. |
| Service interruption | Screens showed fresh → stale at 242 seconds → offline at 317 seconds → fresh after restart. A read-only database check confirmed six missing slots per market between 12:13 and 12:20 UTC. |
| Crash recovery | Owner's disposable worker restarted once in 4.846 seconds. All seven records survived, with zero duplicate slots. |
| Alert drill | 11 failed attempts produced 15 local notifications across clock, market, quality and news. External deliveries were zero. |
| Reliability | The owner's extended monitoring run began. A completed 24-hour assessment and integrated 14-day soak are still outstanding. |

**Version boundary.** The Git baseline is 2ffc349. The workspace includes uncommitted R2 files and a later dashboard disconnect fix. The focused request-handler regression passed. The owner's extracted R2 copy predates that fix. The release ZIP has SHA-256 `b01f9d952f89cc6ccb5ed4d3c3bf139a52e5cf7976cf0f5a7d0a6945accfb1af`.

[Release evidence](review/phase-0-4/REPORT.md) · [Host assessment](review/phase-0-3/REPORT.md) · [Original design](docs/superpowers/specs/2026-12-17-paper-desk-v3.3-design.md)
