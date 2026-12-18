# Paper Desk v3.3 · Phase 0 technical audit

18 December 2026 · Independent offline review

**Decision recommendation — continue fixture development and hold live collection.** The highest-value next step is to lock the timing policy into regression tests. Successful HTTP requests alone cannot establish usable coverage. A qualifying prior day can also lose coverage during forward evaluation. Neither discovery requires live data to reproduce.

## Scope and evidence

Reviewed current Python and C code, test sources, deployment templates, the saved synthetic example, the v3.3 roadmap and design, and the supplied 18 December integration plan. Ran the complete offline suite in a temporary copy, regenerated the standalone dashboard there, and exercised timing and news boundaries. No venue, external news or model request, credential inspection, host configuration change or deployment was performed. The local Unix socket created by the service test was temporary. This audit does not establish strategy performance.

| Area | Assessment and evidence |
|---|---|
| Runtime | Python 3.12, SQLite, Unix file locks and peer credentials, GCC/OpenMP for native simulations at campaign/power.py:16–25. ACL publication requires setfacl at deploy/publish.py:9–13. Freeze the compiler, native runtime and host configuration alongside code. Deployment identities and effective ACLs were not tested. |
| Capture | The collector is implemented, with three GET routes and policy checks at campaign/capture.py:11–45. Nonempty evidence strings and a clock setting cannot independently verify permissions or time accuracy. F1, F3, F4 and F7 block qualifying capture. |
| Trading and risk | desk/market.py:116–159 caps size at 20% of equity and modeled risk at 0.5%, checks shifted exit depth and supports INR fees only. desk/engine.py:90–99,116–174 rechecks entry, delays fills, tracks executable marks, cancels pending intent and handles gaps. These simulations cannot establish actual fill, venue fee or slippage behavior. Require independent venue-rule evidence before interpreting affordability. |
| Research | campaign/selection.py:26–79 implements matched comparisons. campaign/power.py:28–65 uses seeded simulations and block comparisons. campaign/statistics.py:57–105 distinguishes missing evidence, breaches, economics and statistical support. campaign/validation.py:44–81 recomputes results in a separate working directory. F2 can change the forward cost series and F6 concerns revisions. No independent replication of all native paths, false-positive calibration or observed out-of-sample performance was attempted. |
| Ledger and recovery | desk/ledger.py:129–179 verifies source, replays commands, writes durable input before SQLite and checks backups. tests/test_ledger.py:59–106 covers interrupted commits, corruption, drift and restore. campaign/forward.py:42–96 separately locks and replays its own log. Do not extend offline restore results to the campaign database. Require cold restore with full-size evidence and independent manifest verification. |
| Security | desk/__main__.py:38–60 checks Unix peer identity. dashboard/__main__.py:59–65,91–111 restricts the viewer to loopback and requests status. campaign/validation.py:23–41 checks role identity and commitment. An optional outbound model client exists in campaign/experiment.py:62–81. Exclude it from the planned release and verify allowed egress per process. No active security probing was performed. |
| Dashboard | dashboard/__main__.py:20–23 requires a synthetic manifest. The source badge exists in dashboard/view.html:13. Export matched the bundled file exactly. No phone screenshots, browser failure drills or observed charts were verified. |
| News | Current local poll registry and shadow consumer do not implement the proposed lifecycle. F5 demonstrates why confirmed incidents and failed checks need separate tests. |
| Operations | systemd templates are present. No evidence here establishes UPS, clock service, measured network rates, disk endurance or recovery targets. F8 identifies a specific sizing omission. |

## Audit package

- [Critical findings](CRITICAL_FINDINGS.md) details eight findings, including four P0 items with their affected gates.
- [Test baseline](TEST_BASELINE.md) records source identity, execution conditions and reproducible probes.
- [Live data readiness](LIVE_DATA_READINESS.md) maps unresolved gates to plan sections.
- [Remediation roadmap](REMEDIATION_ROADMAP.md) lists proposed work and acceptance evidence.

The review is limited to this snapshot and the checks described above. External permissions, economic assumptions, tax treatment, operational resilience and the absence of all defects remain unverified.
