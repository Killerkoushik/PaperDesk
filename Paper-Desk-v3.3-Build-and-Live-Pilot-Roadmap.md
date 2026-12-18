# Paper Desk v3.3 — Build review and path to a real-money pilot

**Project snapshot · 18 December 2026 · Local Python research and paper-trading system · INR spot**

**Decision today — Keep real capital out of the system.** The next useful milestone is a verified read-only market feed and a monitored paper book. The current application cannot submit exchange orders. It has no qualified strategy, and its strongest evidence comes from generated prices.

| Question | Answer today |
|---|---|
| Can we demonstrate the engine and dashboard? | Yes. The offline demo, historical replay and saved research reports are available. |
| Can we watch genuine market prices in the dashboard? | Further integration is needed. The main charts use a saved synthetic campaign. The pulse button reads the separate offline service. |
| Have we verified actual trading costs on ₹2,000? | No. The 30-day exercise used generated order books and illustrative tariffs. |
| Have we identified an investable rule? | No. All 144 candidates in the synthetic campaign failed at least one screen. |
| Is a deposit, exchange API secret or paid model needed now? | No. Keep real-money allocation to this system and paid model spending at ₹0. |
| What could change that decision? | Verified data, independent calibration, a frozen finalist, successful prospective paper evidence and a separately approved real-money design. |

This review distinguishes **implemented code**, **tests on fixtures**, **observed market evidence** and **authorization**. Each answers a different question. Passing a software test establishes only the behavior covered by that test.

## 1. Project purpose and scope

The research question is whether a predeclared, repeatable rule can beat idle INR after realistic costs on a small portfolio. The project must also be able to conclude that trading is unaffordable, that evidence is insufficient, or that no strategy survived.

- **Primary experiment** — ₹2,000 simulated capital. The ₹1,000 book replays the same intentions to expose rounding and minimum-order problems. It provides no additional independent evidence.
- **Market** — BTC/INR, ETH/INR and SOL/INR spot form one correlated market. Hold cash or one long position. No borrowing, shorting or leverage.
- **Time** — Daily UTC decisions. Four-hour aggregation exists for exploration. It is outside the qualifying daily test.
- **Benchmark** — Idle INR at 0% in the simulator. The economic hurdle is 0.01% of fixed starting capital per calendar day, or ₹0.20 per day and ₹73 over 365 days on ₹2,000. This is a test threshold, not a forecast.
- **Governance** — Research can suggest and test rules. It cannot authorize real orders. A market change, paid experiment or real-money pilot requires separate approval.

The [v3.3 design](docs/superpowers/specs/2026-12-17-paper-desk-v3.3-design.md) is the baseline. The dashboard was subsequently added at the owner's request. That change did not expand the paper-only mandate.

## 2. What has been built

| Component | Implementation and purpose | Evidence or remaining limitation |
|---|---|---|
| Offline execution | [Engine](desk/engine.py) and [market math](desk/market.py) handle decimal balances, order-book walks, stop sizing, entry expiry, risk limits and durable exit requests. | Exercised with fixtures. Full-size simulated fills simplify real execution. Unsupported fee currencies fail closed. |
| Ledger and recovery | [Ledger](desk/ledger.py) uses a single writer, SQLite transactions, a durable input journal, event hashes, replay checks and verified snapshots. | Restart, corruption and recovery cases passed in the offline suite. A hash chain alone cannot defend against someone rewriting the entire system. |
| Local controls | [Service and CLI](desk/__main__.py) expose status, evidence, replay, research and pause through a local Unix socket. Manual resume requires the operator console and an initialized passphrase. | The original service processes scripted fixtures. Its controls are separate from the prospective monitor. |
| Market recorder | [Capture adapter](campaign/capture.py) has fixed public GET routes for metadata, depth and hourly candles. It archives timestamped payloads and hashes. | [Example policy](campaign/policy.example.json) denies use by default. Rights, actual schemas, rate limits, latency, charges and clocks remain unverified. |
| Feasibility | [Cost measurement](campaign/feasibility.py) and [rolling estimates](campaign/rolling.py) evaluate coverage, order sizes, buy and stop-sale viability, and higher fees and spreads. | Synthetic coverage and both book sizes were exercised. No genuine cost table is available. |
| Historical simulator | [Indicators and rule grammar](campaign/rules.py) plus [replay](campaign/history.py) use closed candles, next-open execution, conservative costs, stop gaps, boundary closes and three validation windows. | Scenario estimates. Historical candles cannot establish the depth or executable prices available at a past decision. |
| Strategy discovery | [Campaign protocol](campaign/protocol.py) and [selection](campaign/selection.py) register bounded rules, screen variants, perform stress tests and evaluate matched random entries where applicable. | 144 deterministic versions registered. No survivor. Early rejection means later screens did not run on every candidate. |
| Power and inference | [Python orchestration](campaign/power.py), [C bootstrap engine](campaign/power.c) and [statistics](campaign/statistics.py) evaluate cycle counts, support, cost allocation and terminal decisions. | Full synthetic planning curves were produced. The statistical procedure still requires calibration. |
| Independent validation | [Validator](campaign/validation.py), [calibration runner](campaign/calibration.py) and [deployment templates](deploy/) support separate identities and recomputation from evidence. | The five-role host has not been commissioned or independently tested. No eligibility record has been issued. |
| Prospective paper service | [Forward ledger](campaign/forward.py) and [watchdog](campaign/monitor.py) support a frozen run, primary, scaling, withholding and news books, restart handling and one terminal assessment. | Tested on synthetic inputs. Continuous real-feed protection, daily scheduling and long-run recovery remain unproven. |
| Intelligence and AI | [Source registry](campaign/intelligence.py) records claims, origins, conflicts and falsifiable predictions. [Optional model experiment](campaign/experiment.py) reserves costs before a request. | Permitted news publishers still need integration. No paid calls were made. The qualifying rule stays deterministic and GPT-free. |
| Visual dashboard | [Dashboard](dashboard/) and [standalone HTML](PaperDesk.html) show candlesticks, moving averages, equity, trade markers, risk, activity, research and the trade ledger. | Desktop and mobile browser checks passed. The eight animated characters describe modules. They do not represent eight independently operating AI traders. |

### What the dashboard actually displays

The saved replay covers **3 May through 3 November 2024**, using synthetic dates and prices. The default view opens at the last of 184 daily steps with ETH/INR and mean reversion selected. Changing the market changes the candle chart. Portfolio equity still reflects trades across all three assets. Each validation window starts with ₹2,000 and the dashboard adds the window P&Ls.

Use **Play** to restart the replay. Use **Research** for the final campaign results and **Ledger** for trades closed by the selected day. The pulse button polls the offline desk socket every three seconds when served locally. The standalone HTML does not poll a service. None of these controls sends orders or clears a halt.

## 3. Results and their meaning

### Engineering evidence

- **39 test methods** are present. Prior successful runs covered 35 tests, then two horizon tests and two dashboard tests. These were separate runs. This documentation review checked the files and saved results without rerunning the entire suite.
- Prior checks included stale and future inputs, lot and fee changes, insufficient depth, duplicate decisions, gap losses, watchdog expiry, manual halts, SQLite recovery, unauthorized commands, denied private routes and deterministic replay.
- Two offline demo executions with different Python hash seeds produced identical output. A separate flat synthetic year ended at R1 with zero trades. A forged version commitment was rejected in a test with mocked authority records.
- The saved campaign's code fingerprint matched the current desk and campaign files during this review. That check does not certify the host, browser, live data or model provider.

### Offline execution demonstration

| Book | Starting cash | Final spendable cash | Fees | Withholding reserve |
|---|---:|---:|---:|---:|
| Primary | ₹2,000 | ₹1,984.72166219 | ₹1.53554581 | ₹0 |
| Scaling | ₹1,000 | ₹992.36583109 | ₹0.76777291 | ₹0 |
| Separate reserve replay | ₹2,000 | ₹1,983.48906615 | ₹1.53554581 | ₹1.23259604 |

The scripted demo rejects a second entry while occupied, encounters a gap and closes once despite simultaneous exit causes. Its loss was intentional. The withheld balance remains part of equity. These are separate from the historical campaign results below.

### Synthetic research campaign

The [saved verification report](review/synthetic-v33/REPORT.md) documents 620 generated daily bars per asset and 129,600 scheduled minute slots across three pairs over 30 synthetic days. Both book sizes passed the synthetic two-leg affordability checks. The saved manifest used zero setup and recurring overhead. A real campaign must establish those costs independently.

| Reference rule | Completed validation cycles | Net P&L | Mean net trade R | Maximum drawdown |
|---|---:|---:|---:|---:|
| Breakout above previous 20 highs | 1 | +₹1.67 | +0.167R | 0.13% |
| 10-day average crosses above 50-day average | 3 | +₹2.04 | +0.069R | 0.38% |
| Close more than two sample standard deviations below prior 20-close mean | 12 | −₹21.43 | −0.179R | 1.14% |

**Why 548 days appeared in the report.** The mean-reversion reference had enough estimated trading frequency for the hypothetical planning exercise. At 548 days it projected 30.14 cycles and 96.43% joint support power under the assumed effect and 14-day blocks. Its actual synthetic validation P&L was negative. Power measures the ability to detect an assumed effect. It does not measure the likelihood of profit. A real study must calculate its own horizon.

**Selection outcome.** The 200-version cap included 144 registered versions and 56 unused slots. Of the 144, 139 stopped at the initial performance, benchmark or window checks, three at repriced costs, one after removing the best asset and one in the missing-data stress. The campaign closed with **zero finalists**. The separate deliberately incomplete forward exercise returned **R1**, correctly preserving missing evidence. Neither result establishes whether a real-market edge exists.

### Unresolved calibration finding

In an initial positive-control smoke test, the statistical test detected support while the selection pipeline selected no winner. A single panel cannot establish whether the selector is too strict, the generator is inappropriate or the outcome was due to chance. This is an open engineering issue. Do not loosen thresholds to manufacture a passing result.

## 4. Risk and accounting assumptions to verify

| Control | Current paper policy | Example on ₹2,000 |
|---|---|---:|
| Positions | One across all pairs | One long or cash |
| Exposure | At most 20% of current equity including entry charges | ₹400 ceiling |
| Planned entry loss | At most 0.5% of current equity including estimated friction | ₹10 budget |
| UTC daily loss | Pause entries at 1% of verified opening equity | ₹20 at a ₹2,000 open |
| Peak drawdown | Retire at 5% from recorded peak | ₹100 at a ₹2,000 peak |
| Cost filter | Round-trip cost C cannot exceed one quarter of stop distance S | 1.18% requires at least 4.72% |
| Protective stop | Twice trailing 14-bar mean true range divided by decision close | Varies with the market |

The rupee amounts are illustrative limits at the stated equity. **They do not guarantee a maximum loss.** A price gap, outage or untradeable remainder can produce a larger loss. Halting entries must leave protective exits active.

For rounded notional N, planned risk is **1R = N × (S + C)** and break-even friction in R is **C / (S + C)**. At illustrative friction of 1.18% and a 4.72% stop, the ₹10 budget permits about ₹169.49 before rounding. That is well below the ₹400 exposure ceiling. Both the purchase and the shifted stop-sale must clear minimums, lot sizes, ticks and depth. Never round up simply to qualify.

Trading equity, operating expenses and tax scenarios must remain separate. The simulator uses a 30% illustrative charge on each positive pre-fee sale gain and a separate 1% gross-sale withholding replay. Those inputs are unverified scenarios. Obtain current professional advice for the owner's jurisdiction, account and transaction types before relying on any after-tax figure.

## 5. Ordered roadmap from today

### Step 1 — Establish permission and a test environment

**Owners:** project owner, operator and engineer. **Funds at risk:** ₹0.

- [ ] Confirm the intended venue, account eligibility, automated-use terms, data collection, retention, analysis, display, rate limits and deletion obligations. Record the evidence and review date. Get clarification from the venue where needed.
- [ ] Keep restricted material local. Section 2.3 of the [CoinDCX API terms](https://docs.coindcx.com/) restricts third-party distribution of market data and derived work. Do not send venue data, screenshots or derived research to external models without permission.
- [ ] Obtain pair-specific rules and effective times from [CoinDCX market details](https://docs.coindcx.com/#markets-details). Verify active status, order types, minimum quantity, minimum value, price tick, lot step, precision, fee currency and actual fee tier. Confirm all-in charges against the account. The [venue fee overview](https://coindcx.com/blog/cryptocurrency/crypto-trading-fees-in-india-explained) is background only.
- [ ] Record tax and withholding assumptions with a qualified adviser. Identify setup, subscriptions, hosting, electricity and usage costs. Unknown material expenses block qualification.
- [ ] Review [host provisioning](deploy/provision.sh) on an isolated Linux test host. Establish separate operator, collector, researcher, validator and execution identities. Test file permissions, immutable code, trusted backups, disk capacity and clock monitoring.

**Pass when** the owner has documented permitted use, the host roles are tested and the intended capture configuration is independently reviewed. The policy template's blank fields are deliberate. Do not substitute placeholder attestations. If evidence is unclear, continue only with permitted fixtures.

### Step 2 — Commission read-only live-market monitoring

**Owners:** engineer and operator. **Funds at risk:** ₹0. This step uses public data only.

- [ ] After permission, run a limited capture-quality test before starting the official interval. Check actual API payloads, INR symbols, event timestamps, revision handling, sequence ordering, timestamp units, rate limits, crossed books and resynchronization.
- [ ] Verify that the local clock uncertainty is actually measured and stays within 250 ms. A configured number alone is insufficient. Confirm feed age and delays using recorded event and receipt times.
- [ ] Add a distinct dashboard source for the collector and the prospective paper service. Show source, latest venue and receipt timestamps, age, pair health, missing samples, open exposure, pending exits, halt reasons and current run identity. Keep synthetic, observed and simulated values visually distinct.
- [ ] Test service recovery after process death, laptop sleep, midnight gaps, network outages, disk exhaustion and clock jumps. Confirm the monitor flags unknown values, preserves a pending exit after a rebound and never invents a fill. Verify alert delivery and a named operator response.
- [ ] Test continuous monitoring separately from feasibility sampling. One-minute samples cannot protect an exposed book with a ten-second mark expiry. Check the one-second watchdog, fresh depth around decisions and protective exits.

**Pass when** a supervised soak test demonstrates trustworthy inputs, visible failures and correct recovery. A 48–72 hour soak is a suggested engineering check. It does not replace formal measurement. Stop on permission problems, unexplained gaps or unreliable clocks.

### Step 3 — Run the genuine feasibility study

**Owners:** operator, collector and researcher. **Minimum duration:** 30 consecutive predeclared days, including weekends.

1. Obtain 220 complete warm-up daily bars plus at least 12 aligned months for all three pairs, preferably 24 months. Historical candle backfill supports research only.
2. Freeze the validation dates, rule list, seeds, cost methodology, data requirements, budget, ₹2,000 capital and 0.01% daily hurdle before examining outcomes. Register before the first measurement date. Do not reuse the synthetic result as a real authorization.
3. Schedule 1,440 minute observations per pair per day. Require at least **1,368 valid samples per pair per day**. Keep failed periods and missing decisions in the record. A day can meet 95% coverage while missing the decision itself.
4. Measure ₹50, ₹75, ₹100, ₹150, ₹200, ₹400 and ₹800 plus actual risk-sized orders. Publish median and 90th-percentile cost by pair, size and liquidity regime, including rejection counts.
5. Reprice with doubled fee-related charges and spread, counting incremental impact once. Resize, round down and recheck entry and stop-sale feasibility. Include sensitivity at 15%, 25% and 35% cost-to-stop limits without selecting a favorable threshold.
6. Require at least **two of the same pairs** to pass on at least **six of 30** decisions each in both base and repriced conditions for the primary book. Report the smaller book separately.
7. Run all three references. For each 365-, 548- and 730-day horizon, require at least 30 expected completions using the lower full-history and validation frequency, plus at least 80% joint power for 30 completions and positive statistical support. Evaluate 14-day circular blocks with 7- and 28-day sensitivity. A reversal makes the result inconclusive.

**Decision:** Insufficient evidence means R1. A measured structural affordability failure ends this INR campaign. If any reference clears both power gates, the shortest passing horizon becomes a planning floor. If none does, stop or seek explicit written approval for observation-only research capped at R1. A venue or market switch needs separate approval.

### Step 4 — Resolve calibration and independently select one finalist

Calibration engineering can proceed alongside collection. Broad real-data search requires a successful feasibility report and recorded owner decision.

- [ ] Reproduce the positive-control result with the original seed and identify which screen rejected each candidate. Check whether a known signal is learnable by the registered grammar after fees, lot rounding, exposure limits and delayed fills.
- [ ] Verify that the clustered generator actually produces the specified eight completed cycles in a fortnight and that statistical nulls have zero net mean after costs. Test the selection procedure and terminal support procedure separately.
- [ ] Freeze the generator, seeds and tolerances. Run at least 1,000 independent panels in each of the five cases covering noise, persistent volatility, reversals, clustering and a positive control. Require each applicable one-sided 95% upper bound on false selection or false support to be at most 7%. Verify positive-control sensitivity. Publish failures and unsupported regimes.
- [ ] Validate the selection implementation against the design, including calendar boundaries, no look-ahead, rejected and missing observations, risk controls and costs. Require positive aggregate results in base and repriced cases, positive results in at least two of three windows, positive performance after removing the best asset, drawdown strictly below 5%, and robustness to blackouts, missing executions, delay and nearby parameters.
- [ ] Check exchangeability and serial dependence before the matched-entry test. Fewer than 4,000 possible schedules is insufficient resolution. Enumerate eligible small spaces or use 99,999 seeded draws. Keep the divisor fixed at 200 and require adjusted p ≤ 0.05.
- [ ] Have the isolated validator rebuild results from approved raw evidence. Inject a false signal and forged record to verify refusal. Test that research cannot change execution, credentials, limits, halts or eligibility records.
- [ ] Freeze at most one survivor by the best worst-window net result, then lower turnover, then version hash. Repeat power on that finalist. Its horizon may only stay at or above the planning floor.

**Pass when** the validator independently reproduces the evidence and issues the appropriate version-specific record. A failed calibration, no survivor or unsuccessful finalist power check prevents a qualifying forward run. Do not reset the trial budget or relax screens to force a winner.

### Step 5 — Conduct one prospective live-market paper run

**Owner:** execution operator with independent review. **Funds at risk:** ₹0. **Evidence period:** 365, 548 or 730 days.

- Commit the version, source requirements, schedule, costs, seed list, start, end and hashes before the first unseen observation. Plan for 30 prior days of valid trailing cost coverage and fresh warm-up history. Confirm that the frozen implementation can obtain all required history before starting.
- Exercise the prospective schedule on a nonqualifying rehearsal first. The current implementation marks at midnight UTC and allows one minute for publication before the daily decision. Verify that this schedule is approved, reproducible and achievable under observed timing.
- Require an eligible venue event at least two seconds after intent, conservative clock checks, a maximum book age of ten seconds and a 30-second entry timeout. Reject stale or incomplete data. Monitor full-size executable bids while exposed and retry exits until resolved.
- Keep the primary, smaller scaling, withholding and news-veto books isolated. Preserve all refusals, operating expenses, daily marks, outages, gaps and post-restart actions. A missed observation cannot be repaired retrospectively.
- Queue mandatory liquidation 32 seconds before the endpoint. Prevent further entry. If recovery must continue afterward, preserve the original endpoint assessment.
- Assess once at the scheduled endpoint. Resample recurring daily P&L including idle days, deduct fixed costs once per replicate and compute the 500th smallest of 10,000 means as the one-sided 95% lower bound. Report the 7-, 14- and 28-day checks. Do not extend the test to chase significance.

| Outcome | Interpretation and action |
|---|---|
| R0 — Rejected | Safety breach or adequately evidenced economic failure. Retire the version. |
| R1 — Inconclusive | Missing evidence, fewer than 30 cycles, insufficient power, observation ceiling, conflicting sensitivity or unresolved accounting/exposure. Stay in cash. |
| R2 — Provisional | Economic hurdle passed but statistical support is absent. No deployment. |
| R3 — Paper eligible | Positive lower bound, mean at least 0.01% daily, positive standalone and illustrative after-tax P&L, and all remaining controls satisfied. Eligible only for a new paper run. |

Safety failures take precedence. A properly triggered daily pause alone is not a hard breach. Even R3 cannot authorize real orders.

## 6. Separate decision for a real-money test

**Recommendation:** Require R3 and independent review before considering a limited pilot. This recommendation is stricter than merely testing an exchange connection. The present design prohibits real-money functionality and requires a new design and explicit authorization. No release flag converts this build into a trading account.

A future pilot proposal should answer all of the following before any deposit or trading credentials are introduced.

| Workstream | Required evidence for a future decision |
|---|---|
| Scope and consent | Written approval for the specific account, venue, instrument, strategy hash, permitted order types, maximum total capital, maximum order size, cumulative loss cap, trial duration and responsible operator. Paper limits are not live authorization. |
| Venue and compliance | Confirm applicable legal, tax, account and automated-trading requirements with the venue and qualified professionals. Confirm records required for reporting and reconciliation. |
| Isolation and credentials | Separate execution service and account boundary where available. Restrict permissions to the minimum needed. Disable withdrawal and transfer privileges, protect secrets outside code and chat, test revocation and keep credentials inaccessible to research and models. |
| Execution fidelity | Validate venue acknowledgements, partial fills, cancellations, rejected orders, fee currencies, quantity precision, minimums, dust, stale orders and unknown outcomes after network timeouts. Reconcile before any retry. |
| Independent protection | Demonstrate emergency entry lockout, independent operator intervention, recovery of open orders and positions, and alerting when the primary process fails. Document how protective exits remain possible during a halt. |
| Reconciliation | Match exchange orders, fills, fees, balances, inventory and actual cash movements to the ledger. Any unexplained difference blocks new entries. |
| Dry run | Use an approved venue sandbox if available or a controlled exchange simulator, followed by live-data shadow operation without order submission. Test forced failures and certify recovery with a second reviewer. |
| Pilot acceptance | Define tolerances for price deviation, fees, latency, reconciliation and downtime before the first pilot order. Agree which events stop the pilot immediately. No automatic increase in capital or expansion to other pairs. |

If separately authorized later, start with a supervised execution-quality test whose entire potential loss fits the owner's explicit limit. If the smallest valid entry and exit cannot fit that limit, cancel the pilot. Stop on unexplained balances, duplicate or unknown orders, a protection gap, exceeded limits, loss of operator control or unexpected permissions. Require a written post-test review before any further funding. A successful small order demonstrates execution mechanics only.

## 7. Timeline, deliverables and immediate decisions

| Milestone | Completion evidence | Timing |
|---|---|---|
| Engineering readiness | Permissions dossier, isolated host, dashboard source separation, feed-quality and failure reports | Depends on venue confirmation and engineering work |
| Feasibility | Dated coverage, fee, sizing, affordability, reference and power reports | At least 30 consecutive observed days plus required history |
| Selection | Calibration report, independent validation, one frozen finalist or closure | Design estimate of 6–10 weeks for selection, subject to compute and rework |
| Prospective evidence | One immutable endpoint assessment | 365, 548 or 730 days plus necessary preparation |
| Real-money pilot review | New design, verified execution controls and explicit owner authorization | No scheduled date or guaranteed approval |

The original plan estimated roughly 15–29 months end to end **if all stages proceed**. This is a planning range, not a countdown to trading. Synthetic days contribute zero days to the required observed periods.

### Recommended next work package

1. **Engineer:** reproduce the positive-control issue, document the failing screen and verify null generators before committing resources to the full calibration batch.
2. **Owner and operator:** confirm CoinDCX data rights, actual charges, permission for the intended local research and the operating-cost budget. Keep secrets out of the project and chat.
3. **Engineer:** connect the dashboard to an explicitly labeled read-only observed-data source and prospective ledger. Add freshness, clock, outage and pending-exit visibility.
4. **Independent reviewer:** verify host isolation, rule integrity and emergency recovery in a rehearsal. Record pass/fail evidence.
5. **Owner:** decide whether to authorize a dated 30-day measurement campaign. This decision authorizes observation only. It does not authorize a deposit or order.

## 8. Local reproduction and project references

From the project root on Linux, the following commands exercise offline components. Python 3.12, SQLite and GCC with OpenMP support are used. The dashboard and service tests require local socket access. The nested power calculation can be expensive.

```bash
# Replay the original synthetic execution demo and run the tests
python3 -m desk demo
python3 -m unittest -v

# Start the read-only dashboard, then open http://127.0.0.1:8765/
python3 -m dashboard

# In a separate terminal, inspect the saved campaign and example refusal
python3 -m campaign summary review/synthetic-v33
python3 -m campaign audit review/synthetic-v33/observation

# Optional full synthetic exercise. Supply a fresh directory each time.
python3 -m campaign.check /tmp/paper-desk-review-01
```

The audit command requires a stopped writer for that run. The synthetic check does not run the complete five-case calibration suite. No command above starts market collection, contacts a model provider or submits orders.

| Reference | Use |
|---|---|
| [README](README.md) | Dashboard, CLI, demo balances and recovery |
| [Design v3.3](docs/superpowers/specs/2026-12-17-paper-desk-v3.3-design.md) | Binding stage gates, risk policy and prohibited capabilities |
| [Campaign operator guide](docs/campaign.md) | File formats, roles, handoffs and command templates |
| [Synthetic report](review/synthetic-v33/REPORT.md) | Reproducible historical and power results |
| [Saved manifest](review/synthetic-v33/manifest.json) and [selection record](review/synthetic-v33/selection.json) | Registered trials and rejection evidence |
| [Test directory](tests/) | Engine, ledger, campaign, horizon and dashboard checks |
| [Deployment templates](deploy/) | Review-only host setup and service definitions |
| [Independent v3.2 findings](review/v3.2-independent-verification.md) | Earlier counterexamples that informed the v3.3 controls |

**Bottom line:** The next approval to seek is for a read-only, verified market-data study. There is no evidence-based justification yet for placing a real-money order through this project.
