# Live data readiness

18 December 2026 · **Hold collection. Continue offline work.** This review covers the supplied 18 December integration plan and the existing code. It does not certify exchange behavior, rights or production readiness.

| Gate | Assessment | Evidence needed for release |
|---|---|---|
| 0.1 reproducibility | Partial | TEST_BASELINE.md records the snapshot. Git could not identify HEAD. Obtain a pinned, independently reproducible green run. |
| 0.2 synthetic UI | Partial | Source badge at dashboard/view.html:13 and byte-identical export. Verify persistent watermark, banner and mode transitions on desktop and phone. |
| 0.3 rights | Unverified | Dated permission for collection, local analysis, display, retention, backups, allowed request rates and historical paging. No probing to discover permitted rates. |
| 0.4 host | Unverified | Time-source quality, storage envelope, restart, UPS, network recovery, alerts and restore drill. |
| 0.5 news | Unverified | Approve sources and rights individually. Define which sources are required, their polling intervals and per-source expiry. |
| 0.6 fixtures | Partial | Existing synthetic data and unit tests. Require end-to-end recorder, failure and replay fixtures for every allowed route. |

## Changes required to the proposed plan

1. **A1–A6** · Apply F1, F3 and F4 in CRITICAL_FINDINGS.md. Freeze a UTC minute slot convention and decision cutoff. Keep the feasibility midnight sample distinct from the forward decision at +60 seconds. A dashboard price at 80 seconds can still look fresh per B3 while being ineligible for a decision. Show both states explicitly.
2. **A3 and B1** · Apply F7. Define crash recovery for active compressed segments, independent manifests, and canonical table hashes. Rebuild a disposable database from a fixed raw cutoff. Compare ordered content, source references and historical snapshots.
3. **A5 and A8** · At five-second polling across three pairs, book requests alone reach 36/minute. Three simultaneous five-second candle polls could add another 36/minute. Model other requests, retries and bursts under the permitted cap. Current minimum of seven in campaign/capture.py:21 does not prove capacity. Reserve quota for status and protection. Include F8 in sizing.
4. **B2–B4** · Identify the ledger to display. Existing dashboard status reads the offline desk socket. The campaign watcher uses a separate Run database. Do not infer campaign health from desk availability. Keep manual controls outside the viewer. For planned token access and notifications, state what local authentication material is allowed and how it is isolated. Prohibit exchange and model credentials for this release.
5. **C1–C8** · Apply F5. An hourly feed cannot satisfy a continuous 30-minute expiry by itself. Keep slower feeds optional or choose an approved compatible interval. Define source-specific raw retention before storing bytes. Require allowlisted destinations at every redirect, address checks, bounded decompression, isolated parsing and inert rendering. Test confirmation, conflict, resolution and expiry independently. Report S3 denominators and uncertainty by class on held-out examples. Fifty total stories give no guaranteed S3 sample size.
6. **§9** · A 15-minute poll cannot guarantee detecting a remote fault within 60 seconds of onset. Report onset-to-detection and detection-to-display separately. Record every injected and natural failure, daily valid counts and missing decision cutoffs. A 99% aggregate soak can conceal a sub-95% day. Require owner sign-off on the exact denominators before starting.

The existing plan requires all workstreams before integrated soak. An earlier market-only measurement would require an explicit plan amendment and evidence of isolation. Until then the stated phase gates apply.
