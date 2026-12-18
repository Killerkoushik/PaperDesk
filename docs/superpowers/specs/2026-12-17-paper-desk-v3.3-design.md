# Codex research desk v3.3 · Final paper-trading design

17 December 2026 · Reviewer consensus · Awaiting owner approval

**Start with offline engineering.** A separate go/no-go decision governs each later stage. No evidence currently qualifies a strategy. The first useful deliverable is a reproducible refusal, fill, exit and reconciliation on permitted fixtures.

The owner wants one selectable market, autonomous investigation and verified current evidence. The first question is whether a frozen rule beats cash by enough to justify operating a ₹2,000 paper book. The design makes no profit forecast. Numeric cutoffs are experimental choices. Local development, a hybrid Codex/Python architecture and paper-only operation follow the owner’s direction.

The execution, statistical and economic reviewers agreed to the offline start. Later stages require measured evidence. The scenarios in §9 are test specifications. No trading software has been validated.

## Review decisions

| Challenge | Binding resolution |
|---|---|
| A buy fits but the planned sale is too small | Check both legs after rounding in ordinary and repriced conditions before searching |
| The laptop sleeps or the feed breaks | Durable exit, evidence failure, no invented prices |
| A one-off expense disappears in resampling | Resample recurring observations and apply fixed outlays once per path |
| A few clustered trades look frequent | Model completed cycles and evidence together |
| Many draws but few possible schedules | Check attainable resolution and calibrate the full selection procedure |
| A tax simulation changes which trades occur | Keep the binding scenario on the original fills and the cash-reserve replay separate |

See §9 for acceptance cases and the [independent v3.2 findings](../../../review/v3.2-independent-verification.md) for the original counterexamples.

## 1. Mandate and decisions

The owner wants autonomous strategy discovery, verified evidence about present conditions, independent challenge, and freedom to choose one active market. The owner chose Codex CLI, Python and optional paid GPT, local first and VPS later. The owner authorized paper trading only.

| Approach considered | Trade-off | Decision |
|---|---|---|
| Adapt the entire PumpGrok Solana desk | Reuses launch-specific logic, weak fit for INR accounting and limited historical depth | Reuse selected concepts only |
| Build the simulator and stop there | Validates engineering, cannot address the investment question | Keep as fallback and valid outcome |
| Build the simulator, then search only after costs and power pass | May stop early or need long observation, keeps implausible trades out of research | **Selected under delegated authority** |

- One ₹2,000 primary book. Replay the same intents independently at ₹1,000 to measure rounding, minimums and cost effects. That replay is never a second experiment. Report a separate affordability verdict per size.
- BTC/INR, ETH/INR and SOL/INR spot, treated as **one correlated market**.
- Daily UTC decisions are primary. Four-hour decisions are a separate exploratory comparison.
- If INR fails the gate, USDT pairs may be researched with separate data and both conversion legs. Changing the active market needs owner approval.

- **Benchmark:** idle INR at 0%. A documented alternative deposit rate may be shown separately. It never changes the frozen test. Report the return on the entire book, including uninvested cash.

## 2. Delivery sequence

Estimates assume timely access to permitted data. Each stage has an exit condition. A calendar date alone never unlocks the next stage.

| Stage | Deliverable | Exit or stop |
|---|---|---|
| 1 · Weeks 1–6 | Local service, collector, intelligence log, ledger, deterministic offline replay and halt controls | Pass §9. Begin the 30-day measurement period as soon as data rights and capture quality are verified |
| 2 · Around week 8 | Pair-by-size cost table, rejection reasons, three reference reports, power curves and proposed horizon | Apply §5.5 before spending time on broad research |
| 3 · Another 6–10 weeks | Frozen research manifest, isolated validation service and at most one finalist | If none survives, close this campaign. Recalculate power before forward observation |
| 4 · 365, 548 or 730 days | Prospective paper run, immutable record and one terminal decision | Classify using §7. No early promotion |
| Parallel research · From day one | Source registry, hypothesis queue, critic notes and negative findings. Optional paired experiments after isolation tests | No changes to an active run |

Allow roughly 15–29 months if all stages proceed. Monitoring, replay and negative research results are useful much sooner. Local outages must be visible in the evidence. No assumption of continuous uptime on a sleeping computer.

## 3. Architecture and control

**Research** runs daily and on market, liquidity and news changes. It generates hypotheses, tries to disprove them and replays isolated books. It cannot change the active version, risk limits, account state or halt status.

**Paper execution** is a local Python service independent of the Codex session. It accepts only the frozen version authorized for a run. Unqualified candidates run in isolated simulation. The primary book stays in cash until R3. A later R3 paper deployment starts a fresh run with the same frozen policy.

**Prohibited in this release:** wallet, exchange secrets, private endpoints, signer, withdrawals, leverage, shorting, live toggle, automatic transition to real funds. A real pilot needs a separate design and explicit approval.

**Control:** typed local commands for status, evidence, research, replay, pause and resume. Writes go through the service. Resuming a manual halt needs direct operator confirmation outside model control. Codex is read-only by default except for requesting research and halting entries. No generic shell or SQL tool in the research worker. Local authenticated interface only. Defer MCP and VPS until one local control path passes restart tests.

**State:** single-writer SQLite ledger. Atomic transactions bind run, book, strategy hash, input digest, decision ID, reason, cash, inventory, fees and halt state. Unique IDs prevent duplicate fills. Serialize halt and fill commits and recheck the halt inside each entry transaction. Reconcile before restart. Corrupt or missing state locks entries. Keep restorable snapshots and verify recovery by replay. A read-only collector writes immutable timestamped files with hashes outside the ledger. Record code digest, configuration, dependencies, seeds and source manifest. Compare canonical event streams on replay, excluding wall-clock diagnostics.

**Hardening schedule.**
- *Stage 1:* single writer, typed commands, config the agent cannot write, halt persistence, replay determinism.
- *Stage 3:* separate OS identity for service and agent, a separate validation process that alone issues version-specific eligibility records and rechecks all criteria from evidence, rather than trusting researcher summaries.

---

## 4. Evidence available at decision time

**Data rights.** Check the [CoinDCX API terms](https://docs.coindcx.com/) for the intended collection, retention and use before enabling ingestion. Public accessibility does not establish permission for third-party sharing. Default to local-only processing. Do not send restricted data or derived research to a model provider. If permission is unclear, use permitted fixtures for engineering and flag the evidence gap. Synthetic results never count toward qualification.

**Capture.** Closed hourly candles, UTC daily and four-hour aggregates, book depth, pair status and effective market rules. Record event time, first receipt, revision time, source URL, payload hash and sequence where available. Preserve old revisions. Refresh venue metadata at startup, every 24 hours and on changes. Missing active status, fee tier, minimum value, quantity, increments, precision or depth blocks new entries.

**Two evidence grades.**
- **Selection-grade (Stages 2–3), candle-only.** Historical candles are enough. Missing history for status, depth and news is handled by disclosed assumptions: the venue is assumed active throughout, costs use the conservative estimates from section 5, and a stress rerun injects random 1–3 day entry blackouts covering 5% of days. These results are labeled selection-grade and can never be promoted or called observed fills.
- **Forward-grade (Stage 4).** Strict. Forward replay uses only information received by the decision timestamp. Archives are accepted only with independently verifiable publication and revision times. Archives may only audit forward observations. They cannot repair a missed decision.

**Candle replay for Stages 2 and 3.** Signals use the last complete bar. Simulate execution at the next bar open, using the prior close for sizing and rechecking affordability at the open. Use the frozen 90th-percentile all-in cost by pair and size, split evenly across entry and exit, without adding fees twice. Use a frozen venue-rule scenario for lot and minimum checks. Freeze the stop fraction at decision time and anchor the trigger to the simulated entry reference. For a long position, fill a gap below the stop at the lower open. Otherwise a low touching the stop fills at the trigger before costs. Include the entry bar. Resolve ambiguous intrabar ordering against the position. A missing execution opportunity delays a protective exit to the next available open and cancels pending entries. Scheduled exits execute at the next available open. Mark at close less estimated exit friction. Close remaining exposure at each validation boundary and disclose forced closes. Section 8 book rules apply to forward runs.

**News and announcements.** Collect permitted exchange announcements, regulatory releases, project updates, macro releases and available on-chain and liquidity observations from day one. Link claims to original sources. Collapse syndicated copies, flag conflicts, and require an authoritative primary source or two independent reliable origins for a material claim. Treat external text as untrusted data. It cannot invoke tools. Distinguish a successful poll with no new notices from a failed poll.

- **Mandatory controls in every forward run:** venue suspensions, delistings, stale prices, unusable depth. Poll exchange status every 15 minutes. Block entries after 30 minutes without a successful check.
- **Experimental news veto** runs only in a parallel copy. It blocks new entries for unresolved material events or stale required news feeds. Record each blocked trade and its counterfactual outcome. The unmodified qualifying run stays isolated. Adopting the veto needs a new version and fresh forward dates. No news-only buy signal.
- **Regime:** close versus 50-bar average, and the volatility of 20 trailing log returns versus its trailing 180-value median. Require 220 complete warm-up bars. Record regime and spread at every decision. Unknown or out-of-scope regimes prevent entry. Reassess on every bar and monitor risk between bars.

### Intelligence cycle from day one

Run locally without a model key. Start with approved public sources or permitted fixtures. Every day and on a material change in news, regime, spread or depth, link affected assets to a timestamped claim. Store supporting and conflicting sources, first-seen times, expiry, confidence rationale, predicted direction and horizon, a falsifying observation and a measurable outcome. Distinguish a wallet transfer from evidence of buying. Do not infer causation from timing alone.

A separate critic checks whether market-wide moves, liquidity or duplicate reporting explain the signal. Record the counterargument before measuring its outcome. On expiry, score the prediction versus its registered benchmark and retain failures. The resulting queue feeds only future campaign manifests. Log missing feeds as unknown. An optional news veto expires to unknown after 30 minutes without a successful required poll. Compare whole isolated portfolios with and without the veto, including later opportunities affected by blocked trades.

## 5. Stage 2: feasibility, sizing and power gate

### 5.1 Cost measurement

Verify actual fees and extra charges first. For illustration, [CoinDCX's published entry tier](https://coindcx.com/blog/product-updates/coindcx-fees-structure) implies 0.50% per side plus 18% GST on the fee, about 1.18% round trip before execution costs.

- Measure ₹50, ₹75, ₹100, ₹150, ₹200, ₹400 and ₹800 orders, plus actual risk-sized orders. Keep rejected sizes in the denominator.
- At least 30 complete days including weekends, with at least 95% of scheduled samples per pair per day. One-minute samples for feasibility, fresh snapshots around actual decisions. Respect authorized rate limits.
- Report coverage and median and 90th-percentile cost by pair and liquidity regime.
- Use fractions throughout. Estimate round-trip cost **C** from fees plus buy and sell volume-weighted prices relative to the same midpoint. That counts spread and book impact once. Use the trailing 90th-percentile cost at the next larger measured size, or the current estimate if higher. Iterate down to a feasible rounded size.
- In simulation, charge observed fills and fees once. Never deduct C again.

### 5.2 Gate and sizing

- Stop distance **S** = 2 × trailing 14-bar mean true range ÷ decision close. Freeze that fraction at the decision.
- Require **C ≤ 0.25 × S**. Report sensitivity at 0.15 and 0.35 without choosing the best outcome.
- Size before rounding = the lesser of 20% of equity including entry charges, and 0.5% of equity ÷ (S + C). Recheck exact costs, cash, risk and venue limits after rounding down. Never widen a stop or round up to meet a minimum.

| Optimistic fee-only example | ₹1,000 | ₹2,000 |
|---|---:|---:|
| Intended loss budget | ₹5 | ₹10 |
| Smallest qualifying stop at C = 1.18% | 4.72% | 4.72% |
| Approximate maximum notional before rounding | ₹84.75 | ₹169.49 |
| Maximum exposure as share of equity | 8.5% | 8.5% |

**Feasibility is a two-leg test.** Before any reference validation, obtain 220 prior daily bars plus at least 12 aligned months for all three pairs under §6. Permitted candle backfill supports exploration only. Measure depth over a predeclared consecutive 30-day interval. If coverage fails, keep the failed period on record. Do not cherry-pick the best days. The week-eight target assumes this history and prompt collection.

At each scheduled daily close in that interval, test each pair on a fresh flat book at each size. Count missing observations as refusals. Use the full interval’s cost table as a disclosed feasibility scenario. For an actual forward decision use only the prior 30 days and the current executable book. Check the rounded sellable quantity after base-denominated charges, minimum quantity and notional, price tick, lot step and available depth at the modeled stop. Use a parallel downward shift of the current bid ladder by the stop fraction for this estimate. A gap can still defeat it. Reject residual unsellable inventory at entry. Never inflate the size to clear a minimum.

Require at least two of the same pairs to pass at 20% or more of all scheduled decisions each under **both** base and repriced stress in the primary book. Double fee-related charges and spread together while retaining measured incremental market impact once. Reapply the filter, resize and recheck both legs. The 8.5% exposure figure is conditional on the base example. Repeat the process for the smaller book as a separate affordability report. A diagnostic shock that applies higher friction to unchanged intended trades cannot rescue a failed repriced test. Missing data means inconclusive. A measured structural failure ends the experiment before selection and says nothing about signal quality.

### 5.3 One definition of risk

Let N be the rounded position value, S the stop fraction and C the estimated complete round-trip cost fraction on that size. For each accepted trade freeze the planned rupee risk **1R = N × (S + C)**. Recheck that it fits the budget. Gaps and execution shortfalls can cause a realized loss greater than 1R.

- C / S is the cost-to-stop filter. Its cap remains 25%.
- **Break-even gross return in R = C / (S + C)**, at most 0.20R under that filter. Calculate it per trade.
- At N = ₹169.49, S = 4.72% and C = 1.18%, planned risk is ₹9.99991 and estimated cost is about ₹2. The trade needs 0.20R gross to cover that cost.
- Report mean gross and net trade R using each trade’s own frozen denominator. Gross uses midpoint-to-midpoint gains before costs. Net uses actual simulated fills less explicit fees. Reconcile the difference to realized friction. Never subtract estimated costs from net fills again. Report fixed overhead separately and subtract it from portfolio results. With zero trades, expectancy is undefined.

### 5.4 Reference basket and power

Reserve three of 200 slots. Run each rule separately with identical costs, stop logic, capital limits and tie-breaks. Use closed UTC daily bars. Enter only after the decision. Each rule exits on its protective stop or after ten completed bars, whichever comes first. No same-bar re-entry.

| Reference | Entry |
|---|---|
| Breakout | Close exceeds the highest high of the previous 20 bars |
| Trend | 10-bar simple average crosses above the 50-bar average |
| Mean reversion | Close is below the previous 20 closes’ mean by more than two sample standard deviations |

For each, report eligible signals, rejected orders, completed cycles, fraction invested, distribution of holding times, gross and net R, uncertainty and exposures by asset. A ten-day maximum is not a minimum. Early exits release capacity and idle gaps consume it. Estimate annual frequency as 365 × completed cycles / elapsed calendar days including idle days. Use the lower of full-history and walk-forward frequencies for projections. No sample means unavailable. A verified zero count means zero.

For exact accounting calculate the cash and quantity changes for each leg using the fee currency, venue rounding and actual simulated notional. The 0.20R example is a planning approximation. With proportional INR charges f = 0.0059 on each side, no spread or rounding, break-even appreciation is (1+f)/(1−f)−1, about 1.1870%. At 40 cycles, ₹10 planned risk each and average friction of 0.20R, the ₹73 annual hurdle needs about 0.3825R gross per cycle. ₹1/day overhead raises that to 1.295R. Publish the actual hurdle with the reference results.

**Primary measure.** Set δ = 0.01% mean daily net P&L as a fraction of fixed starting capital A. For ₹2,000 that is ₹0.20/day or ₹73 in 365 days before income tax. For day t, x[t] = (change in marked trading equity less recurring external costs) / A. Include idle days. Let F be one-time external costs in rupees. The result for H days is mean(x) − F/(H × A). Reconcile it to rupee P&L. Report conventional trading returns and drawdown separately. Never compound the additive measure.

**Planning power.** For each H in 365, 548 and 730 days draw 10,000 seeded synthetic paths of H days from the aligned validation series. Use uniform overlapping [circular blocks](https://bashtage.github.io/arch/doc/bootstrap/timeseries-bootstraps.html) of 14 consecutive days, wrapping and trimming the last block. Resample x, exposed-day indicators and completed-cycle flags jointly. Include intraday holds as exposure. Center and shift exposed days only. With exposure share q, add (δ + F/(H × A) − mean(x))/q to each exposed x before drawing. Idle costs remain intact. Zero exposure, missing evidence or degenerate samples give no qualifying estimate. This is a planning model, never synthetic trade evidence.

For each path use the same lower bound as §7 with F applied once per replicate. Report the probabilities of 30 or more completed cycles, a positive lower bound and their intersection. Require the intersection to be at least 80% plus at least 30 expected cycles by the conservative frequency estimate. This is joint support power, not the probability of R3. Publish Monte Carlo uncertainty, smallest passing effect, 7- and 28-day sensitivity, clustering and strongest-window omission. If an alternate block length reverses the joint gate, mark inconclusive. Cache block sums and seeds. Benchmark computational cost before launching nested simulations. Never silently reduce draw counts.

### 5.5 Decision at the feasibility report

1. Missing rights, insufficient coverage or unavailable required evidence yields R1. Fix collection or stop. A measured affordability failure ends this INR experiment.
2. For each reference find the shortest H with at least 80% joint support power and at least 30 expected cycles. If any qualify, unlock selection with the shortest feasible H as the planning floor. Report all three results. A single failure cannot veto the market.
3. If none qualify, stop the qualifying campaign. Options are research-only observation with an acknowledged R1 ceiling, a separately approved market switch, or stopping. Record the operator decision. Failure of three references does not prove a market has no edge.
4. Recompute both criteria with the frozen finalist’s walk-forward returns and conservative frequency. Choose the shortest passing H at or above the floor. If none passes, apply step 3. Commit the horizon, dates, costs, rules, data requirements and hashes before unseen observations. No extensions based on performance.

## 6. Stage 3: selection (triage, not inference)

Forward evidence is the real test, so selection only has to avoid wasting a forward run on junk. Its results are hypothesis generation.

**Registration.** Before inspecting validation results, register the hypothesis, economic rationale, source requirements, eligible regimes, rules, parameters, exits, maximum holding period, invalidation, costs, seeds and test dates. Track every rejected and failed attempt. Cap one campaign at **200 candidate versions**, including manual and GPT variants. No counter reset on the same validation data.

**Grammar.** Deterministic trend breakouts and mean reversion using returns, volume, price averages and volatility, with fixed lookbacks from 5, 10, 20 and 50 bars. Up to three clauses with AND/OR. No generated executable code. Freeze the search manifest first. An independent critic records contradictory evidence, alternative explanations and likely failure conditions. Keep a searchable registry of versions, source links, negative findings and retirement reasons.

**Data and windows.** At least 12 aligned months after warm-up, preferably 24 or more, from candle history. Reserve the last six months as three consecutive two-month walk-forward windows with expanding training. Purge holdings crossing boundaries. No future data in features or universe selection. Use the frozen Stage 2 cost assumptions as a labeled scenario throughout candle history, never as a claim about contemporaneous spreads. Break simultaneous ties by lowest estimated cost, then symbol.

**Benchmarks.** Cash (0%), costed equal-weight buy-and-hold, and randomized entries matched on asset, regime and planned risk and holding limits. Report benchmark differences, turnover, trade count, drawdown, net expectancy in R and asset attribution.

**Screens (all required):**
- Positive net aggregate in the base case and in the doubled-fee and doubled-spread stress.
- Positive in at least two of three windows.
- Positive after removing the best asset and rerunning.
- Maximum drawdown strictly below 5%.
- Entry filter C ≤ 0.25 × S respected on every entry.
- Robust to the random-blackout stress, delayed fills, nearby parameters and data loss. Report fragile results.

- Before any tests, freeze stress settings. Use 100 seeded blackout schedules, a one-bar entry delay, adjacent allowed lookbacks and a separate 5% missing-execution-data test. Require positive aggregate net results for at least 90% of stochastic runs per stress and a majority of available neighbors, a positive delayed result and no risk-control violation. For the missing-execution stress, suppress simulated execution opportunities on 5% of days while retaining closed signal bars. Missing signal bars in normal operation block entries until warm-up is restored. If the test produces no evaluable observations, mark it inconclusive.

### False discovery controls

Lock the full manifest, including all three references, before observing their Stage 2 validation outcomes. Unused slots stay empty. New ideas go to future research. Neighbor perturbations are diagnostic only, never selectable unless already registered. Keep the divisor at 200.

For each validation window stratify by asset and pre-decision regime. Freeze the observed count of signal proposals before occupancy checks per stratum. Uniformly sample that many distinct eligible pre-signal time slots without replacement in each stratum. Replay proposals chronologically using the same tie-breaks, occupancy, risk, stops and exits. Never match realized duration, trade count or future liquidity. Report differences in exposure and fills. Justify exchangeability within strata and test for serial dependence. If unjustified, return R1 for that candidate.

Compute the number of possible equiprobable schedules from the product of stratum combinations. Fewer than 4,000 cannot clear 0.05/200. Inspect ties and duplicate outcomes too. Enumerate up to 99,999 possible schedules using the exact fraction including ties. Otherwise take 99,999 independent seeded draws and use [the plus-one estimate](https://pubmed.ncbi.nlm.nih.gov/21044043/) for mean daily performance at least as high as observed. Adjust with min(1, 200 × raw p). Require adjusted p ≤ 0.05. Early rejection at exceedance 25 is allowed with a reported lower bound. Mark insufficient resolution separately from a negative signal.

**Calibration before use.** Freeze the simulator, seeds, null generators and tolerances before examining results. Test at least 1,000 independent synthetic panels per case with shared market dates across rules. Include zero-edge independent noise, persistent volatility, regime reversals and eight cycles in a single fortnight. Preserve costs and simulate zero net mean for the statistical null. Run the selection pipeline and terminal support test separately. Require the one-sided 95% exact binomial upper bound on any false selection per campaign and on false statistical support per applicable null to be ≤7%. This is a proposed engineering tolerance, not a guarantee of a 5% error rate. Include a known positive control to detect a procedure that always rejects. Report winner-score distributions, family counts, effective diversity and unsupported regimes. Failed or missing calibration blocks qualification. Synthetic tests cannot earn R3.

**Freeze at most one survivor** by highest worst-window net return, breaking ties by lower turnover, then version hash. If no candidate survives, close the campaign and record why. Do not loosen screens to find one.

---

## 7. Stage 4: forward evidence

One frozen finalist, one isolated primary book, ₹1,000 as a scaling replay. Run for the committed horizon H. Perform **one scheduled terminal assessment**:

- One-sided 95% percentile lower bound using circular blocks as specified below.
- Count operating costs and idle days.
- One confirmatory attempt in this release. Commit hashes, H, start/end, source requirements, fees policy, seed list and cost allocation before the first new observation. A new qualifying attempt requires a new design and new dates. Never extend or switch the final rule mid-run.
- Use the 500th smallest of 10,000 ordered replicate means, with no interpolation. Each replicate draws circular 14-day blocks from the unshifted recurring forward series and subtracts F/(H × A) exactly once. Run 7- and 28-day sensitivity checks. A reversal of statistical support blocks R3 as R1. Use the same support test in planning and calibration.
- Require complete daily marks, all scheduled decision records and uninterrupted protection while exposed. Unknown evidence stays unknown. Queue a mandatory liquidation decision 32 seconds before the fixed UTC endpoint, block later entries and apply normal execution rules. Unresolved exposure at the endpoint is R1 absent R0. Continue protective recovery outside the test without rewriting its endpoint.

**Expense boundary.** Include direct data subscriptions, dedicated hosting, metered compute, incremental electricity and mandatory external services needed to reproduce and operate the frozen rule. Charge one-time setup and campaign research outlays once on day one in the accounting report. Strip this charge from the recurring resampling input before applying F once. Accrue recurring charges daily and usage charges on consumption. Exclude pre-existing hardware, sunk general software development, owner time and unrelated optional experiments from the gate and show their known costs separately. Use actual incremental costs in rupees with a frozen estimation method. Unknown material expenses prevent R3. Maintain a trading ledger for market risk and a reconciled standalone return series for economic evaluation. External overhead reduces standalone returns, never simulated exchange cash. Apply daily and peak trading halts to marked trading equity. Show standalone drawdown separately.

**Two separate verdicts**

1. Statistical support requires the one-sided 95% lower bound on mean net daily return to exceed zero. This tests superiority to idle cash.
2. Economic adequacy requires the observed mean daily net return to reach δ, positive standalone rupee P&L and a positive illustrative after-tax result. Show the excess or shortfall in rupees as well as the rate. Disclose whether the lower bound also exceeds δ. An observed return above δ alone cannot establish that the true effect exceeds δ.

Apply the following rows in order. Record every failed condition even when an earlier row determines the label.

| Level | First matching condition | Action |
|---|---|---|
| R0 · safety | Peak drawdown retirement or an enforced-control violation | Stop entries immediately and retire version |
| R1 · inconclusive | Observation-only ceiling, missing evidence, fewer than 30 cycles, failed power prerequisite, unresolved accounting or exposure | Stay in cash |
| R0 · economic rejection | Nonpositive net mean or failure of the economic hurdle with adequate evidence | Retire from this campaign. Do not infer the true effect is zero |
| R2 · provisional | Economic hurdle met but statistical support absent | No deployment |
| R3 · paper eligible | Both verdicts pass and every remaining control passes | Eligible for a new paper run only |

An otherwise unclassified failure defaults to R1. A daily safety pause alone is not a hard breach. Report primary and scaling books separately. No extrapolation to other markets.

## 8. Execution, accounting and recovery

**Forward fills.** Use decimals and full-size all-or-none simulated fills. This simplifying assumption can miss partial fills. Do not claim production execution fidelity. Require a trustworthy venue event time at least two seconds after the intent, receipt by processing time, no future event and event age ≤10 seconds. Require measured clock uncertainty ≤250 ms and apply the delay and freshness tests conservatively across that uncertainty. Reject crossed, incomplete and out-of-order books. A gap in a delta feed invalidates it immediately until full resynchronization. Independently validated full snapshots need no delta continuity. Tie-break by event time, venue sequence then persisted ingest ID among available books. Never use later arrivals retroactively.

Walk offers to buy and bids to sell. Reject insufficient depth. Recheck rules, fees, cash, health, size, halt epoch and both-leg feasibility in the entry transaction. Freeze the cost method, never a stale venue tariff. Cancel if repricing violates constraints. Expire pending entries after 30 seconds, on restart or on a halt. On a halt committed first, old intents remain invalid after resume. A fill committed first retains exit protection.

**Monitoring.** One position per isolated book. Anchor the stop to the accepted entry book midpoint. On each valid update compare full-size executable bid VWAP with that midpoint × (1−S). At or below triggers an exit. A one-second watchdog checks time since last valid mark, clock jumps and sleep, without requiring a fresh update each second. Compare wall and monotonic time across restart. Known gaps, loss of executable depth, suspension or unusable clocks invalidate immediately. A silent mark expires after ten seconds. Never create prices during an outage.

**Exit priority.** Persist one pending exit per position on a stop, timed close, horizon, drawdown retirement or loss of protection. Record all causes. Retry on fresh eligible books until fully closed, even after rebound, halt or restart. Exit requests have no entry timeout. Loss of monitoring while exposed permanently caps the run at R1 unless R0 applies. Untradable dust stays visible with unknown liquidation value. Block new entries. Atomically persist the fill, fee, inventory and closure once. Recover from the last committed event and replay the durable input log before admitting new intents. If recovery cannot establish continuous coverage, apply the same evidence failure.

**Risk limits.** Mark trading equity at executable liquidation value less exit charges. Gate entries on a 1% loss from UTC opening equity or 5% drawdown from recorded peak. A peak breach retires the run. Persist manual and peak halts. Only reset daily loss at midnight with verified equity. Unknown opening marks keep entries blocked. No agent can override the limits. Gaps can exceed the planned risk budget.

**Accounting scenarios.** The primary economic verdict uses unchanged fills and the standalone costs in §7. For each closed trade, deduct a binding illustrative charge of 0.30 × max(0, simulated gross sale consideration − matched purchase consideration), both before explicit fees. Do not offset losses. Use this only for the after-tax hurdle. Midpoint gains serve only for performance attribution. A ₹10 midpoint gain with a ₹6 actual pre-fee gain incurs ₹1.80 in this scenario. Separately replay a hypothetical 1% gross-sale withholding reserve. Report unavailable cash and skipped trades, never treat the reserve as permanent expense or let a skipped loser improve the binding result. Reconcile any reserve credit without double counting on the same fills. These are scenario assumptions, not verified tax rules.

### GPT experiment

Keep the qualifying run deterministic and GPT-free. Start paid research at ₹0. A paid experiment requires an explicit rupee cap, permitted inputs, a price snapshot and a worst-case pre-call reservation. Reject calls on unknown costs or insufficient budget. Include failed calls and retries. Reconcile actual cost before releasing the reserve. Never share restricted source data or derived analytics without permission.

Compare isolated deterministic and GPT-assisted arms on identical dates, data, candidate budgets and risk settings. Register model version, prompt hash, structured outputs, sources, rejected proposals and all costs. Require independent critique. Measure incremental net rupees after API charges, drawdown and missed opportunities. Any benefit requires replication on fresh data before proposing a future policy change. No model output can place an order or edit a running rule. A model outage leaves execution unaffected.

## 9. Acceptance by stage

1. **Stage 1.** Offline replay with an entry, refusal, exit and exact balances. Duplicates, crash recovery, halt races, stale feeds, stop gaps, unauthorized resumes, toy future-data leaks, denied private routes, deterministic replay from hashes.
2. **Stage 2.** Data rights verified. Published coverage, cost, sizing, break-even R and power report before any search. Both illustrative sizes tested, including minimum-order failures. The horizon rule reproduces from stored data.
3. **Stage 3.** Trial manifest, null tests and frozen finalist reproduce from hashes. An injected false signal is rejected by validation. Research cannot mutate execution (OS identity separation in place).
4. **Stage 4.** Isolated forward observation. Terminal classification and every refusal reproduce from the ledger. Restart with an active halt. News comparison optional.

Use the [PumpGrok review](../../../review/PumpGrok.md) for reusable replay, ledger and risk patterns. Review AGPL provenance before copying code. Leave package layout, CLI spelling, index choices and test framework to the builder.

### Additional acceptance cases

| Input | Required outcome |
|---|---|
| C = 1.18%, S = 4.72% | Cost-to-stop 25%, break-even 0.20R |
| One reference fails, another qualifies | Report both and allow selection if the other gates pass |
| 40 completed cycles in 365 days with early exits | Project 40 annual cycles |
| 24 versus 25 exceedances in 99,999 draws | Adjusted p = 0.050 versus 0.052 |
| Mean 0.006% daily, positive lower bound, otherwise adequate | Statistical pass, economic rejection |
| Mean 0.012% daily, nonpositive lower bound, other checks pass | R2 |
| Both verdicts pass but only 29 cycles | R1 |
| Any request above remaining GPT cap | Deny before sending |

### Additional adversarial cases required before relying on the corresponding stage

| Scenario | Expected decision |
|---|---|
| ₹101 purchase, 8% stop, hypothetical ₹100 sell minimum | Reject before entry. ₹92.92 cannot clear the minimum |
| Doubled fee-only C = 2.36%, ₹2,000 book, hypothetical ₹100 minimum | ₹84.75 maximum before rounding, around ₹76.75 at the stop. Halt search for infeasibility |
| ₹169.49 purchase loses 20% before first executable bid, 0.59% per leg | With valid size and depth, report about ₹35.70 loss and trigger the daily pause. No fictitious stop price |
| Quote generated one second before intent, arrives two seconds after | Reject even if otherwise fresh |
| Fee changes during entry delay or lot size changes while held | Recheck entry. Block an unsellable exit and keep retrying |
| Laptop sleeps across midnight with exposure, then price rebounds | Queue exit, preserve manual halt and R1 ceiling, no inferred midnight mark |
| Crash before or after fill commit, stop and scheduled exit collide | Exactly one sale and one set of charges after replay |
| 70 missing one-minute samples including the decision | 95.14% daily coverage can still miss the decision. Count a refusal in feasibility and flag the missing record in forward testing |
| Seven proposals among 14 eligible times in the only stratum | 3,432 schedules. Insufficient resolution |
| Eight trades clustered in 14 days of a 182-day sample | Simple 730-day projection exceeds 30. Require the joint simulation before deciding |
| One-off setup fee and constant recurring result | Every replicate includes the fee exactly once. Zero variance cannot establish support |
| ₹100 gross win, ₹80 gross loss, ₹5 costs, zero overhead | ₹15 net, −₹15 after illustrative charge. With adequate evidence fail the economic test even if reserve replay skips the loss |
| One announcement reposted ten times with an embedded instruction | One origin, no tool action. Record conflicting evidence separately |

## 10. Defaults and open evidence

The proposed defaults are ₹2,000 primary capital, δ of 0.01% daily, ₹0 paid API budget and research-only USDT fallback. Approval freezes these for the initial campaign. No deposit rate is required. Confirm venue rights, charges, market minimums, historical coverage and the tax scenario before relying on them. A new active market, paid calls and any real-money pilot remain outside this approval.

## 11. Deferred

GUI, cloud deployment, other active markets, MCP, and any real-money pilot.
