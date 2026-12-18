# Independent offline re-audit of F1–F7

18 December 2026 · Scope limited to the timing, shadow veto, candle and archive changes. The original findings and baseline describe the earlier snapshot. The follow-up checks below used isolated fixtures. No venue, model, external news service, production clock or deployed account was contacted.

**Decision recommendation — continue offline integration. Keep live collection and qualification on hold.** The tested corrections address the specific timing and replay failures. The operator still needs evidence for rights, trusted timestamps, host readiness, rate limits, backup and recovery. This review gives no clearance for orders or real funds.

## Independent runs

- In an isolated copy of campaign, desk and tests, 22 targeted tests passed together in 16.700 seconds on campaign fingerprint `e97b117198cb293751013e47d14d0021c466906e4e7a069e41ae1bd8e7a742bb`. Command was `python3 -B -m unittest tests.test_archive tests.test_measurement_timing tests.test_veto tests.test_clock tests.test_forward_timing`. This is a focused subset. The maintainer owns the final integrated suite.
- The subsequent malformed-anchor regression `tests.test_archive.Archive.test_null_commitment` passed separately in 2.679 seconds after the verifier was tightened. The fingerprint then read `59a74ccce1a8158ada170d0594435e265e95ec7bace068110e312bbffb24d5fe`. Changes continued during this review.
- Independently exercised the collector loop, parser, file storage and feasibility calculation in temporary directories. Only the venue response, clock, clock report and sleep were simulated. The clock began 30 seconds before midnight, advanced in 200 ms sleep steps and incurred a fixed per-request delay. Each book had a venue timestamp 100 ms before receipt. Each pair had six possible minute cutoffs from 00:00 through 00:05 UTC, a 60-second cadence and a shared 70-request/minute budget.

| Lead | Simulated delay per request | BTC slots | ETH slots | SOL slots |
|---|---:|---:|---:|---:|
| 5 seconds | 100 ms | 6 | 6 | 6 |
| 5 seconds | 1,800 ms | 6 | 6 | 0 |
| 8 seconds | 100 ms | 6 | 6 | 6 |
| 8 seconds | 1,800 ms | 6 | 6 | 6 |

The five-second runs preceded journal integration. Both eight-second runs included 25 attempts each through Journal, seal, verify, measured and calculate. These are virtual-time scenarios. Real filesystem writes occurred, but their wall duration did not advance the simulated clock. The results cannot establish a safe lead or achievable coverage on a host.

## Findings after correction

| Finding | Verified change | Residual limitation |
|---|---|---|
| F1 | UTC grid and late-book rejection pass the targeted checks. | Serial requests can starve the last pair. Measure end-to-end tail latency including status, clock checks, journal writes and rate limiting. An eight-second lead also leaves less margin against the ten-second book age cap. |
| F2 | Prior-day counts and cost bands survive the next day's 00:01 observation at exactly 1,368 samples. | Forward costs take the first valid receipt per minute. Feasibility uses the last available book through a cutoff. Preserve this distinction in pre-registration. |
| F3 | During the review, a changed tick 100 ms before cutoff left the prior book eligible under the old rules. The corrected pending sample now uses current rules. The new regression and status-age tests passed. | The collector still derives status from market details. Verify its semantics and freshness independently of news. |
| F4 | Measured-bound fixtures, missing evidence, predated clock reports, future and stale venue timestamps were exercised. | The configured /usr/bin/chronyc binary was absent here. Confirm socket access, CSV layout, reference age within 60 seconds and timestamp meaning on the target host. |
| F5 | Initially an unknown poll caused a TypeError in Run.append, and malformed notices could escape the registry. After correction the tests cover missing and expired feeds through SQLite replay, malformed input, simultaneous incidents and explicit resolution. | The shadow experiment still needs source validation, independent origin checks, scheduled windows and held-out evaluation. Unidentified blocks need an operator resolution procedure. |
| F6 | A close corrected at +40 seconds entered the +60 second digest. A +80 second correction did not change it after replay. | The delayed-run test substitutes authorization in a temporary trial. No actual exchange publication latency or cross-process delivery deadline was measured. |
| F7 | Sealed journal round trips, policy mismatch, missing and substituted records, incomplete attempts, rotation and malformed commitments are covered. The initial permissions gap prompted collector traversal and closed-journal publication changes. | Verify closed capture handoff with distinct OS users. Publish the non-writable journal, raw files and operator anchor to authorized readers. The seal covers recorded attempts. Missing scheduled work still needs denominator reconciliation, and tampering before the first independent seal remains a risk. |

## Remaining release conditions

The saved synthetic observation rejected replay under the modified code with “code changed”, consistent with the commitment check. Preserve its original matching sources. Do not rewrite old commitments to admit new code. Require a fresh, independently pinned test baseline before approval.

F8 host capacity was outside this re-audit. See [the capacity sample](CAPACITY.md) for its measured scope. Run a representative soak with failure injection, cross-account access checks and an independent restore before qualifying evidence. A passing unit suite does not establish these properties.
