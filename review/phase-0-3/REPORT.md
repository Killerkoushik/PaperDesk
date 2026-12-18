# Phase 0.3 initial infrastructure review

18 December 2026 · Local Linux Mint 22.3 host · Offline only

The dashboard was stopped at the owner's request. The user service reported inactive and port 8765 had no listener. No deployment, system settings changes or exchange requests were made.

## Host evidence

| Area | Observation | Readiness |
|---|---|---|
| Clock | NTP synchronized via systemd-timesyncd. The clock adapter expects chronyc and a chronyd socket. Both are absent. | Blocked. No measured uncertainty acceptable to the current collector. Confirm a read-only timing source and verify stale, drifting and missing evidence before use. |
| Compute and storage | Eight visible processors, 7.7 GiB RAM, 1.7 TiB free on one rotational SATA drive. Temporary storage shares the same disk. | Space available today. No independent local backup medium verified. Measure sustained write latency and restore on the intended host. |
| Power | AC present. Battery full charge capacity 19.71 Wh against 35 Wh design. | Runtime, sleep inhibition, lid behavior, UPS and recovery after power loss unverified. No power interruption attempted. |
| Network | Wi-Fi up, Ethernet down at inspection. | No wired fallback or sustained availability demonstrated. |
| Roles | ACL tools available. No five dedicated paper accounts or installed role map found. | Cross-account handoff untested. |
| Supervision | Temporary dashboard had no restart policy. Collector and watch templates specify restart on failure. | No watchdog or independent alert delivery demonstrated. Dashboard remains off. |
| Permissions | Example policy denies collection. No approved operating policy established by this review. | Keep capture disabled pending owner evidence and scope approval. |

## Isolated drills

[Results](results.json) and [reproducible script](drills.py). From the project root run `PYTHONPATH=. python3 -B review/phase-0-3/drills.py`. The script creates temporary files and terminates only its own disposable journal writer.

The actual scheduler and journal processed 43 attempts using virtual time and mocked transport. Ten minutes of simulated DNS, timeout, HTTP 429 and HTTP 503 failures produced 30 failed book requests across three pairs. Only minute 0 and minute 11 counted for each pair. A same-disk restored copy verified against the original seal. Separate interrupted-write and injected disk-full trials both prevented sealing incomplete records.

These checks establish gap preservation and refusal of incomplete archives. They do not establish real network recovery, rate-limit backoff, automated restart, backup durability or clock accuracy. The collector currently continues its fixed cadence on HTTP errors. Test Retry-After handling, backoff and alert delivery before any soak. Qualification remains on hold.
