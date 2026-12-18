# Remediation roadmap

18 December 2026 · Proposed sequencing only. No changes to the implementation or operational permissions were made.

| Order | Responsible role | Deliverable and exit evidence |
|---|---|---|
| 1 | Maintainer and independent reviewer | Pin the audited snapshot. Record a clean full suite and retain its manifest. Review TEST_BASELINE.md and approve exact clock, cutoff and revision rules. |
| 2 | Market data and research | Turn F1–F4 and F6 into failing fixtures before changing behavior. Exercise the production collector parser, feasibility, rolling costs and Run through the same timeline. Include midnight, late status, revision and outage cases. |
| 3 | Market data and research | Correct sampling, status, measured time and calendar eviction. Hold the 10-second freshness rule fixed. Pass the fixture matrices and explain every difference between feasibility and forward samples. |
| 4 | Storage and operations | Implement F7, canonical ingest and restart-safe manifests. Rebuild at fixed cutoffs. Verify raw tampering, missing segments, exact replay and decision digest equality. Benchmark F8 including restoration. |
| 5 | Viewer and operator | Add persistent labels and age/eligibility indicators. Verify offline and stale states, inaccessible write paths, identity of the monitored service and phone/desktop views. |
| 6 | News research | Implement F5 in the isolated copy. Evaluate a held-out labeled set. Replay identical market inputs with and without news faults and compare primary ledger hashes. |
| 7 | Owner and operator | Resolve rights, explicit collection authorization, host, rate budget and alerting before any public requests. Sign plan thresholds and host readiness. Validate actual payload semantics only within approved scope. |
| 8 | Independent reviewer | Complete all approved chaos tests and the proposed nonqualifying 14-day integrated soak. Record actual incident timeline, recovery, coverage and cold restart results. |
| 9 | Owner and research | Freeze pre-registration and dates. Start the separate 30-day measurement only after sign-off. Preserve failed intervals. Reassess affordability, prior history and power before any forward test. |

**First work package** should contain deterministic timing regressions, including the exact 1,368-minute day at the rolling boundary. This can proceed on fixtures without accounts, host purchases or permission to contact a venue. Keep the current snapshot as a comparison point.

Stop qualification if elapsed time, status, archive completeness or scheduled decision evidence cannot be verified. Preserve failed inputs and reasons. Never use backfill to repair a missed prospective decision. Neither a passing suite nor a successful measurement authorizes real orders.
