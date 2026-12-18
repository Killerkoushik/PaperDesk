# Findings from the Phase 0 audit

18 December 2026 · Paths refer to the repository root. P0 blocks the indicated evidence gate. P1 requires correction or explicit isolation before that component is used. P2 concerns operational assurance. Severity reflects research integrity and availability in a paper-only system.

## F1 · P0 measurement · Sampling phase controls coverage

**Reproduced.** `campaign/capture.py:136–152` rounds each receipt up to the next UTC minute and retains the last candidate. `desk/market.py:67–70` limits event age plus uncertainty to 10,000 ms. `campaign/feasibility.py:54–69,93` requires 1,368 accepted slots per pair each day. The proposed A1 interval of 60 seconds alone does not guarantee these slots. Current capture schedules relative to request start at lines 88–114. The example policy specifies 5 seconds.

At second 49 even a successful response with 100 ms event lag and 250 ms uncertainty is 11,350 ms old by the cutoff. The isolated probe in TEST_BASELINE.md accepted 0/1,440 at seconds 1 and 49, and 1,440/1,440 at second 55. These are book checks with simplified rules, not a full feasibility pass.

Anchor requests to fixed deadlines with measured latency margin. Freeze a late-arrival and duplicate policy. Require replay tests across all 60 phases, jitter and midnight with exact expected counts. Bursts cannot fill earlier misses.

## F2 · P0 forward · Cost history can lose a qualifying minute

**Reproduced.** `campaign/rolling.py:13–39` keeps the first receipt in a floored minute, then evicts by elapsed time. Its coverage check instead uses 30 complete UTC calendar days. `campaign/forward.py:104–110,224–227,242–248` ingests before the delayed decision. At day 30 00:01, a new sample reduced day zero from 1,368 to 1,367. The prior day can fail qualification solely because the next day's data arrived. Even for full days, dropping midnight can change the cost sample.

Retain observations through the end of their last required calendar day. Define whether the first-in-minute forward and last-before-boundary feasibility policies may differ. Verify identical prior-day counts and P90 costs immediately before and after the new minute, including a day with exactly 1,368 valid samples.

## F3 · P0 measurement · Daily metadata cannot supply current status

**Integration conflict.** A1 proposes a daily rules refresh. Today `campaign/capture.py:101–114` requests metadata every 900 seconds. `campaign/feasibility.py:59–62` rejects metadata older than 1,800 seconds. `campaign/monitor.py:36–38` derives status from the same record. `desk/engine.py:47–53` independently expires status after 30 minutes and `desk/market.py:59` expires rules at 24 hours. The present 15-minute refresh should be preserved until independent status arrives.

Keep timestamped active-status evidence separate from rules and fees. Test status ages 1,800,000 and 1,800,001 ms and rules ages 86,399,999 and 86,400,000 ms. Verify expired or suspended status blocks entries even with healthy news.

## F4 · P0 observed evidence · Clock quality is asserted

**Code inspection.** `campaign/capture.py:16–22,66–71` copies a configured number into each book and requires a timestamp key. No measured clock sample or monotonic duration accompanies successful responses at lines 98–100. A timestamp-free book raises KeyError during normalization. A receipt-only fallback as suggested in plan §2 cannot prove an event occurred after intent under design §8 and `desk/engine.py:132–133`.

Persist measured uncertainty, sample age, event semantics and send/receipt times. Classify missing timestamps explicitly and exclude such books from forward eligibility. Test stale, future, absent and pre-intent events and a clock step. Require a documented independent time source before qualifying observations.

## F5 · P1 shadow experiment · Confirmation and freshness are conflated with clearance

**Reproduced at the registry boundary, traced through the run.** At `campaign/intelligence.py:36–49,72–90` a single official suspension yields confirmed evidence and therefore unresolved=false. No material-event window is represented. The same file can return success for 30 minutes. `campaign/forward.py:205–207` stamps each success with processing time and retains it across failures. At line 143, another 30-minute grace applies. A feed last seen at minute zero can therefore look clear to the news copy at minute 40.

Keep the original successful source timestamp and separate confirmation, impact and resolution per pair. Propagate UNKNOWN immediately upon expiry. Require BLOCK for an active confirmed suspension, UNKNOWN when the only required feed goes silent, and CLEAR only after successful recovery with no active event. Verify that the primary portfolio remains unaffected by experimental news. This finding does not establish bypass of the separate venue status gate.

## F6 · P1 forward · Revised candles can diverge between layers

**Code inspection.** `desk/market.py:10–28` selects eligible revisions. `campaign/monitor.py:30–34` updates hourly records and emits aggregates. `campaign/forward.py:198–204` appends only strictly newer daily closes. A same-close correction received before the decision can be ignored. Selection history deliberately takes first-seen versions at `campaign/capture.py:155–163`. No retrospective use of future information was demonstrated.

Declare the revision policy for each use. Replay an original close at +10 seconds, a correction at +40 seconds and another at +80 seconds against the +60 second decision. Preserve all versions, prove the selected digest matches policy and prevent later data rewriting decisions.

## F7 · P1 measurement · Per-file integrity does not prove completeness

**Code inspection.** `campaign/capture.py:105–109,120–133` names files by content and verifies present files. Deleting one leaves no independent record of its absence in this reader. Failed requests are skipped during replay. Coverage can reveal some lost slots, but cannot identify all lost retries or replaced files.

Record expected slots, attempt IDs, typed failures, sealed segment lengths and a separately retained manifest commitment. Verify removal, substitution, tail truncation, partial writes and UTC rotation. Distinguish a recorded failed attempt from an unexplained absence.

## F8 · P2 operations · Restart and disk targets remain unproven

**Capacity risk.** `campaign/monitor.py:94–109` appends roughly once per second even when idle. `campaign/forward.py:51–76,82–93` checks integrity and reprocesses the full SQLite log at startup. At one append per second, 365 days means 31,536,000 rows before warm-up. Plan A8 sizes market payloads only. The synthetic year test uses daily calls to process at `tests/test_horizon.py:25–37`.

Benchmark cold restart, disk growth, fsync latency and full restore on representative long logs. Include primary, backups, raw and derived stores. Accept the plan's proposed two-minute restart and ten-minute reboot targets only after measured drills on the chosen host.
