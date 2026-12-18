# Campaign operator guide

This is the research and prospective paper simulator for [v3.3](superpowers/specs/2026-12-17-paper-desk-v3.3-design.md). It uses the existing Python engine. It contains no exchange order transport. The original demo, service and ledger remain independent. All examples here are educational synthetic engineering checks.

## Reproduce the synthetic campaign

Use Linux, Python 3.12, GCC with OpenMP and SQLite. Run in the project root. No Python packages or model keys are required.

```sh
python3 -m unittest -v
python3 -m campaign.check /tmp/desk-synthetic-01
python3 -m campaign audit /tmp/desk-synthetic-01/observation
```

Use a fresh directory per fixture run. The check generates 620 days of synthetic bars for each pair, freezes 144 candidates, evaluates 129,600 synthetic minute slots, computes both size gates, runs three reference rules, benchmarks the nested calculation, runs power and attempts selection. The final forward check deliberately omits data and must end at R1. No selected strategy is required for that isolated negative test.

To run the same steps separately, use the following commands in order. Stop if the gate returns no horizon. The optional forward demo uses a synthetic rule and can never confer eligibility.

```sh
python3 -m campaign demo /tmp/desk-synthetic-02
python3 -m campaign power /tmp/desk-synthetic-02
python3 -m campaign select /tmp/desk-synthetic-02
python3 -m campaign summary /tmp/desk-synthetic-02
python3 -m campaign forward-demo /tmp/desk-synthetic-02
```

The following command is a separate, potentially very long calibration job. It runs 1,000 synthetic panels per case with the frozen manifest and saves one result per panel. Restart the same command to reuse completed panels. A smoke test or positive result on one panel never satisfies calibration.

```sh
python3 -m campaign calibrate /tmp/desk-synthetic-02
```

### Reading a campaign

| File | Contents |
|---|---|
| manifest.json | Frozen source digest, seed, venue scenario, expense policy, 144 default trials and remaining capacity |
| history.json | Closed candles keyed by pair |
| measurement.json | Scheduled and observed counts, per-size p50 and p90, refusals, two-leg affordability in normal and repriced conditions |
| references.json | Full and walk-forward runs, cycle rates, expected R, illustrative gross interval, exposure and joint daily series |
| power.json | Three horizons, block sensitivity, benchmarked 10,000 × 10,000 nested paths, joint probabilities and standard errors |
| selection.json | Screen results and the single winner or recorded closure |
| calibration.json | Panel counts, exact one-sided binomial bounds, positive control, family counts and diversity |
| final_power.json | Re-estimation for a survivor, with the planning floor enforced |
| observation | Separate prospective commitment and replayable SQLite ledger |

Decimals are serialized as objects with the single key `decimal` and a decimal string value. Use `desk.fixtures.decode` to read these files and `encode` to create compatible inputs. All event times and schedule arguments are Unix UTC milliseconds. The historical simulator rounds estimated cash debits up and credits down to eight decimal places. The forward engine uses each verified fee step. Synthetic costs, rights and tax treatment cannot be treated as venue facts.

The power engine jointly resamples recurring daily values, exposure flags and completions. It solves the minimum shift required for each nested replicate, using the same random numbers across the effect curve. It applies the fixed expense once. Its inner loop uses double precision, and the accounting ledger uses Decimal. All three block lengths must pass. The smallest passing effect is estimated from the 8,000th ordered outer threshold. The performance benchmark uses 32 paths and is excluded from the estimate.

## Host separation and permissions

No OS users, services, scheduled tasks or paid accounts are created by running the demos. On a separately approved clean Linux host, review `deploy/provision.sh` before using it. It creates five system accounts, a root-owned code installation, a disabled policy and a root-owned role map. The service templates in `deploy/` are deliberately uninstalled. The deployment requires named ACL support, setfacl, systemd, Python and GCC. Root administration and authentic permission evidence are external prerequisites.

Use the same immutable code snapshot and Python environment for all roles. Do not execute validator or execution commands from a research-writable checkout. Production records pin the code and inputs. Identity checks reject shared role UIDs. The role map binds one registration, one validator record and one execution directory. Retain all files, including failed studies. There is no command to reset an attempt.

The operator owns registration and decisions. The collector owns raw observations. Research needs read permission to published inputs and a private workspace for its own outputs. The validator independently reconstructs results in private storage. Execution reads the validator record and a private copy of the approved inputs. Use read-only snapshots or `publish.py PATH READER...` as the owner to give the intended roles read access to closed JSON files. The publish service follows newly captured files. Do not grant a role write access to another role's files. In particular, copy published inputs into a role's own private folder before adding its outputs, retaining owner identity on the operator decision for validator checks. All handoffs must preserve the pinned contents. The validator rejects an altered campaign or a mismatch with the operator record.

## Approved collection only

Review the [CoinDCX API terms and public endpoints](https://docs.coindcx.com/) for the exact proposed use. Section 2 restricts sharing market data and derived work. Keep all observations and analytics local. The empty policy template denies capture. Supply documented rights, local retention permission, fee verification, market-rule verification, capture verification, start and expiry, measured clock uncertainty, request limit and polling interval. A string is an operator attestation, never an automated legal determination. Each tariff entry under BTC/INR, ETH/INR and SOL/INR needs effective time, tick, tier, currency, all-in fee fraction and fee_step. INR fee currency is supported. Other charge models need independent verification and implementation before use.

The collector is a separate process with fixed HTTPS GET routes for metadata, full spot order books and hourly candles. It records failures and raw responses in hourly archive directories. It discovers pair identifiers from metadata. It requires a usable venue timestamp, supported numeric fields and valid ladders. It does not synthesize absent metadata. Confirm rate limits and clock quality with the venue. A five-second interval for three books can require more than 36 requests/minute. A sixty-second cadence is insufficient for continuous protection. The operator must explicitly verify the chosen capture policy before activating it.

The clock adapter requires a fresh synchronized chrony report via the local Unix socket. Use a restricted read-only facility. Do not grant administrative clock access to the collector. Verify the report format, privileges and update interval on the intended host before use. Enter evidence references in `clock_source_verified` and `book_event_time_verified`. The `uncertainty_ms` setting is an upper limit of at most 250 ms. Failed or missing measurements invalidate the response. A receipt alone cannot establish a venue event time.

Book requests follow a UTC grid. Choose a `book_interval_ms` of at least 1,000 that divides 60,000 and a `book_lead_ms` strictly between 0 and 10,000. The 8,000 ms example is provisional. Budget for all three serial requests, synchronous disk writes, clock queries and feed lag. Feasibility uses the last available book through the minute cutoff, validates the latest applicable status and rules and counts each slot once. Forward costs use the first accepted receipt per minute across the preceding 30 complete UTC days. Forward decisions freeze the latest eligible close at the scheduled deadline. Historical selection retains first-seen revisions.

For approved news feeds, set `feeds` to a mapping of source identifier to official-source boolean. Local permitted feed adapters publish JSON poll records in `ARCHIVE/notices/SHA256_OF_SOURCE.json`. Fields are received, success and notices. Each notice contains pair, canonical claim, canonical origin, direction (-1, 0, 1) and url. Use common origin identifiers for syndication. Use a unique stable `incident_id` for each material incident across sources. An official `resolved: true` notice must match that ID, pair and claim. Unidentified confirmed blocks require review. The material claim codes are `suspension`, `delisting`, `maintenance`, `chain_halt`, `security_incident`, `regulatory_action` and `protocol_upgrade`. The registry consumes structured events only. Feed text classification and scheduled windows still need separate validation. Failed polls, old polls and empty successful polls are distinct. Text never drives tools. An optional veto affects only the news copy. The intelligence SQLite file records counterarguments and predictions separately from the official ledger.

## Staged commands

Use the following command forms only with approved evidence and the respective role. Paths refer to role-local snapshots. These are templates, not a script to run unattended.

```text
operator    python3 -m campaign register DIR --input HISTORY --policy POLICY --start UTC_MS
collector   python3 -m campaign capture ARCHIVE --policy POLICY
# Stop collection and the follow publisher. Use a dedicated closed archive.
collector   chmod 400 ARCHIVE/attempts.sqlite
collector   python3 publish.py ARCHIVE operator research validator
operator    python3 -m campaign seal ARCHIVE
operator    python3 -m campaign verify ARCHIVE
operator    python3 publish.py /var/lib/paperdesk/operator/archive-seal.json research validator
research    python3 -m campaign measure DIR --archive ARCHIVE --policy POLICY
research    python3 -m campaign power DIR
operator    python3 -m campaign decide DIR --action proceed --start FORWARD_UTC_MS
research    python3 -m campaign select DIR
research    python3 -m campaign calibrate DIR
validator   python3 -m campaign validate DIR --archive ARCHIVE --policy POLICY --start FORWARD_UTC_MS
execution   python3 -m campaign freeze DIR
execution   python3 -m campaign watch RUN --archive ARCHIVE --policy POLICY
execution   python3 -m campaign audit RUN
```

The role map now includes an operator-owned `archive_seal` outside the raw directory. Use the closed archive only for measurement and independent validation. Keep each future collection separate. No old archive or missing attempt may be silently converted into verified evidence. The journal records attempts before requests. An interrupted attempt prevents sealing. Preserve the failed interval and investigate. The independent seal detects later changes, but does not prove the collector was honest before sealing. Slots skipped before dispatch appear as missing coverage. Automated explanation of every such gap and independent periodic commitments remain open.

HISTORY contains bars, rules, exchangeable, setup, daily and optional custom proposals. Use the data shapes returned by `campaign.example.history()` and `venue()` as schema examples only. Provide at least 220 warm-up days and twelve aligned months for each pair. Supply a documented exchangeability argument. A blank argument prevents the matched-schedule test from passing. The three named references occupy the first three slots. The deterministic generator uses 141 additional versions. Each custom proposal uses clauses and join, never source code. Freeze all entries before results. Custom ideas discovered later must wait for new evidence and a new approved design.

The decision alternatives are stop, switch and observe. Switching records an intent only. Observe requires a written R1 acknowledgement. Approval cannot rescue a failed affordability or power gate. Independent validation repeats feasibility, reference evaluation, power, selection, finalist power and calibration without trusting research caches. No record is issued for synthetic data or a failed gate.

Start the paper monitor at least 30 days before the committed start for trailing cost coverage, and provide recent aligned warm-up candles. It uses the UTC boundary for marks and a predeclared one-minute publication delay for prospective daily decisions. The decision uses the previous closed day only. The watchdog detects local gaps, stale marks and clock discontinuities. A PAUSE file in the execution directory latches a halt. A restarted exposed book must exit. A missed terminal mark cannot be backfilled. Audit is offline and requires stopping the writer. At the endpoint unresolved protection continues without revising the assessment. The research, news and reserve copies do not grant deployment authority.

## Optional model experiment

The default cap is ₹0. Nothing in the campaign CLI sends a model request. `campaign.experiment.Budget` and `openai_proposal` are separate library interfaces. A separately authorized experiment requires an isolated budget database, a permitted constant prompt, an explicit model, a verified INR-per-token snapshot, model input maximum, expiry time, source and API key. The [Responses API](https://developers.openai.com/api/docs/quickstart) receives only a constant grammar prompt. No venue data or derived market analysis is included. The adapter reserves worst-case charges before sending. Errors leave the reservation held until reconciled. The comparison helper scores paired rules on the same panel. No proposal can change an executing policy.

## Outstanding operational evidence

Only offline engineering is exercised here. Real venue payload compatibility, the five-role deployment, the full calibration campaign, model billing and an uninterrupted prospective observation have not been verified. The optional feed adapters require a permitted local publisher. The nominal setup, recurring costs, monitoring accuracy, availability and estimate of tax need owner verification. The current terminal and selection code must not be relied on for qualification before the calibration and deployment tests pass.
