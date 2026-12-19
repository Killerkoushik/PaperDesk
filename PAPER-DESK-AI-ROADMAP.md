# Paper Desk | Proposed autonomous AI architecture and implementation roadmap

**19 December 2026 · Design proposal for R3 onward**

## 1. Product objective

Evolve the existing project into a continuously operating AI system. The AI monitors approved markets, ranks opportunities and decides when to enter, hold, reduce, exit or abstain. It proposes size and timing for every discretionary trade. An independent risk service enforces the owner's limits and can force protective action. The owner controls capital, permitted markets, model releases, emergency stops and resumption.

Start with BTC/INR, ETH/INR and SOL/INR. Retain the ₹2,000 primary simulation, ₹1,000 comparison and 0.01% daily net hurdle as research assumptions. Optimize for repeatable net results within risk limits. Measure opportunity capture, trade count, turnover and latency alongside fees, spread, impact, operating costs and drawdown. A model may choose zero trades.

**Recommendation.** Extend the repository. Preserve the deterministic campaign as a benchmark and register the AI research track independently. The previous observation plan excludes streaming, external models and order submission. Each expansion needs an explicit scope decision before activation.

## 2. Proposed architecture

```text
Approved market streams + REST snapshots
         ↓
Sequence checks → durable event journal → replay and training datasets
         ↓
In-memory order books → timestamped features ──────────┐
                                                     ↓
Approved news → isolated classification → context → local decision model
                                                     ↓
                                      cross-market opportunity ranking
                                                     ↓
                                      trade intent or recorded abstention
                                                     ↓
Owner limits + account state → independent risk service → approval or refusal
                                                     ↓
                                          paper execution adapter
                                                     ↓
                                 fills → ledger → reconciliation → reports

Independent supervisor → health, data quality, latency, alerts and emergency pause
Offline training → independent evaluation → approved registry → pinned runtime
```

Keep the paper adapter as the only execution destination through validation. A separately authorized pilot would introduce a restricted venue adapter behind the same risk and reconciliation interfaces.

### Responsibilities and failure behavior

| Component | Responsibility | Failure response |
|---|---|---|
| Market gateway | Subscribe, sequence, deduplicate, timestamp and rebuild books from snapshots after gaps. | Invalidate the affected book until resynchronized. |
| Feature service | Compute returns, volatility, spread, imbalance, executable depth, liquidity and data age using only information available at decision time. | Mark missing or expired features and suspend dependent entries. |
| News service | Cluster sources, track revisions and produce time-limited structured context. Optional language models run asynchronously on permitted content. | Treat feed text as untrusted data. Expire stale context and apply the configured veto policy. |
| Decision model | Estimate opportunity, uncertainty, expected cost and horizon. Rank candidates across markets and propose action, size and expiry. | Abstain on timeout, unsupported regime, invalid output or insufficient confidence. |
| Independent risk service | Enforce capital, per-asset exposure, loss, drawdown, liquidity, price deviation, turnover, order-rate and cooldown limits. | Deny new exposure on a breach or inconsistent state. Preserve a tested protective exit path. |
| Execution and ledger | Assign unique intent IDs, simulate fills, record fees and reconcile cash, inventory and pending actions. | Resolve uncertain outcomes before replaying an intent. Pause on reconciliation failure. |
| Model registry and supervisor | Pin feature, model and policy versions. Watch drift, latency, health and restarts. | Halt affected decisions, alert the owner and allow rollback to a validated version. |

Use one fast, local inference path initially. Technical, depth and regime models can contribute separate scores if they improve held-out results. Benchmark a compact statistical model and a tree-based model before adding deep learning. Keep news interpretation, retraining and dashboard queries outside the latency-sensitive path.

### Minimum audit record

For every decision, persist event and receipt times, decision deadline, source sequence, snapshot digest, feature version, model hash, policy hash, market, proposed action, size, score, uncertainty, expected cost, risk result, reason and subsequent execution outcome. Include missed deadlines, rejected intents and abstentions. Preserve enough input evidence to reproduce decisions after a restart.

## 3. Implementation sequence

| Release | Engineering work | Evidence required to advance |
|---|---|---|
| **R3 · Data and isolation** | Pin the tested release and subsequent fixes separately. Create an isolated development branch and data directories. Define event, snapshot, feature, intent and risk interfaces. Build a local streaming simulator, reconnect logic, clock probe and latency instrumentation. | Replay duplicates, gaps, out-of-order events, clock jumps and disconnects. Rebuild identical book state and show zero duplicate credited events. |
| **R4 · Research and training** | Build point-in-time datasets, cost-aware labels, chronological splits and reproducible training. Diagnose the existing positive-control calibration discrepancy. Train simple baselines and register artifacts. | Prove features use information available at the cutoff. Reproduce evaluation from a frozen dataset. Report all candidates, including failed models. |
| **R5 · Shadow decisions** | Run AI against replayed or approved observed inputs. Log buy, sell, hold and abstain decisions. Build the independent risk service, dashboard comparisons and model rollback. | Inject invalid outputs, stale inputs, excessive size, inference timeouts and duplicate intents. Demonstrate refusals and deterministic replay of recorded decisions. |
| **R6 · Autonomous paper trading** | Connect accepted intents to the paper engine. Add partial fills, latency, cancellation, queue assumptions, constrained liquidity and conservative slippage. Reconcile after crashes. | Match ledger balances, positions, costs and decision digests after replay. Verify loss limits, emergency pause and protective exits under faults. |
| **R7 · Operational qualification** | Commission service roles, power and network recovery, independent backups, phone alerts and missing-heartbeat detection. Measure model drift and resource use. | Complete fault drills and a documented 14-day integrated soak. Restore on a separate device and verify alert delivery. |
| **R8 · Prospective validation** | Freeze the winning model, thresholds, costs, dates and evaluation criteria. Run it alongside the deterministic benchmark and a news-disabled comparison. | Independent reviewer reproduces net results, drawdown, sample adequacy and stress tests. Inconclusive results keep the system in research. |
| **R9 · Optional controlled pilot** | Subject to separate owner authorization, specify the venue, account, exact approved model, capital and loss caps, order types, emergency intervention and rollback procedure. | Require independent operational review, restricted permissions, tested order reconciliation and explicit sign-off before any capital is exposed. |

## 4. Speed and opportunity capture

The existing minute stream can exercise monitoring and recovery. Sub-minute decisions require an approved event feed with measured update frequency, sequence semantics and enough depth history to simulate the intended trading horizon.

1. Timestamp venue event, local receipt, book update, feature completion, inference, risk decision, dispatch and acknowledgement separately. Use monotonic time for local elapsed durations.
2. Report median, p95 and p99 latency, queue age, event loss, stale decisions and missed opportunities under normal load and recorded bursts.
3. Estimate how long apparent opportunities persist after costs. Set the decision deadline from that measurement. Expire decisions that outlive their input snapshot.
4. Benchmark the complete path on the intended host. Test slow disk, CPU contention, delayed news and browser polling. Use bounded queues and explicit overload states.
5. Compare additional trades with their incremental net outcome, exposure and drawdown. Reject speed improvements that compromise evidence, risk checks or reconciliation.

## 5. Data, model and evaluation gates

- **Collection.** Document approved sources, storage, retention, display, training rights and request limits. Verify host clock uncertainty and actual venue rules. Keep synthetic, historical, observed and paper records distinguishable through every layer.
- **Research.** Preserve an untouched chronological test interval. Exclude overlapping label windows across splits. Fit preprocessing within each training fold. Track dataset hashes, model versions, seeds, dependencies and the full trial budget.
- **Economics.** Compare against cash and the existing deterministic rules. Include rejected opportunities, idle periods, operating costs, spread, fees, delay and impact. Stress higher costs, gaps, outages and adverse liquidity. Report sensitivity to fill assumptions.
- **Calibration.** Reproduce the registered positive control and false-selection tests. Adapt frequency, dependence and power calculations to the AI horizon before fixing its evaluation period. The original 365/548/730-day framework belongs to the existing campaign.
- **Operations.** Proposed soak targets are ≥99% valid scheduled samples per market outside documented injections, zero unreported gaps, fault visibility within 60 seconds, alert delivery within five minutes, process recovery within two minutes and reboot recovery within ten minutes. Track the 250 ms clock bound separately from inference latency.
- **Feasibility.** Preserve the original 30 consecutive predeclared days of market measurement, at least 1,368 valid baseline minutes per market per complete day and separate decision-time coverage. Add event-level completeness and latency tests for the fast AI path.
- **Model changes.** Train offline. Compare candidates against the active model, require independent promotion and exercise rollback. Keep model access separate from credentials, risk-policy writes and halt clearance.

## 6. First development milestone

**Deliver a complete offline AI decision replay for one market, then expand to all three.**

| Workstream | First deliverable |
|---|---|
| Release engineering | Reproducible source baseline, isolated R3 branch, separate databases and regression suite including the dashboard disconnect fix. |
| Data engineering | BTC/INR event replay with sequence checks, snapshot reconstruction, receipt-time features and injected gaps. |
| AI research | A small baseline model, deterministic comparator and time-ordered evaluation with explicit trading costs. |
| Risk and execution | Versioned intent schema, independent refusal rules, simulated execution and ledger reconciliation. |
| Dashboard | Source mode, model version, decision timeline, confidence, cost estimate, rejection reason and end-to-end latency. |
| Independent audit | Repeat the run from raw events and verify identical decisions and ledger outcomes. Test rejected, expired and duplicated intents. |

**Exit test.** Replay the same input twice. The system must explain each decision, reject unsafe or expired intents, preserve missed events, reconcile the paper ledger and publish a latency report. Synthetic inputs can validate this engineering path. Evaluating market advantage requires approved observed data.

**Owner decisions before external operation.** Confirm the venue and data rights, allowed model providers and data sharing, target host, operating budget, risk limits, alert recipient, backup device and evaluation thresholds. The initial milestone can proceed using local fixtures.
