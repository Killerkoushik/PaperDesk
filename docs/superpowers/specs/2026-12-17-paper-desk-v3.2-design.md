# Codex research desk v3.2 · Paper trading plan

17 December 2026 · Revised design for approval · Based on the owner’s v3.1 plan

**Decision to make:** Can a frozen rule beat idle cash by enough to justify operating it on ₹2,000? The first useful result is a cost and feasibility report around week eight. The desk can stop there. A negative result preserves capital and is worth recording.

The owner selected autonomous research, one authorized market at a time, a hybrid Codex and Python architecture and paper trading only. Numeric thresholds below are proposed experimental controls. No performance has been observed yet.

## Changes from v3.1

| Correction | Where it affects the build |
|---|---|
| Count fees inside planned risk | §5.3 defines 1R consistently after rounding |
| Estimate trade frequency from observed cycles | §5.4 includes time in cash and early exits |
| Control false discoveries | §6 screens the whole registered family |
| Test three reference rules | §5.4 separates market feasibility from a single strategy |
| Start intelligence work immediately | §4 records what was knowable and why an idea failed |
| Measure GPT’s incremental value | §8 isolates paid experiments with a zero default budget |
| Separate statistical and economic success | §7 reports two verdicts and requires both for R3 |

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
| 3 · Another 6–10 weeks | Frozen research manifest, isolated validation service and at most one finalist | No survivor ends this campaign. Recalculate power before forward observation |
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
- **Selection-grade (Stage 3), candle-only.** Historical candles are enough. Missing history for status, depth and news is handled by disclosed assumptions: the venue is assumed active throughout, costs use the conservative estimates from section 5, and a stress rerun injects random 1–3 day entry blackouts covering 5% of days. These results are labeled selection-grade and can never be promoted or called observed fills.
- **Forward-grade (Stage 4).** Strict. Forward replay uses only information received by the decision timestamp. Archives are accepted only with independently verifiable publication and revision times. Archives may only audit forward observations. They cannot repair a missed decision.

**Candle replay for Stages 2 and 3.** Signals use the last complete bar. Simulate execution at the next bar open, using the prior close for sizing and rechecking affordability at the open. Use the frozen 90th-percentile all-in cost by pair and size, split evenly across entry and exit, without adding fees twice. Freeze the stop fraction at decision time and anchor the trigger to the simulated entry reference. For a long position, fill a gap below the stop at the lower open. Otherwise a low touching the stop fills at the trigger before costs. Include the entry bar. Resolve ambiguous intrabar ordering against the position. A missing execution opportunity delays a protective exit to the next available open and cancels pending entries. Scheduled exits execute at the next available open. Mark at close less estimated exit friction. Close remaining exposure at each validation boundary and disclose forced closes. Section 8 book rules apply to forward runs.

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

- Stop distance **S** = 2 × trailing 14-bar mean true range ÷ entry reference price. Frozen.
- Require **C ≤ 0.25 × S**. Report sensitivity at 0.15 and 0.35 without choosing the best outcome.
- Size before rounding = the lesser of 20% of equity including entry charges, and 0.5% of equity ÷ (S + C). Recheck exact costs, cash, risk and venue limits after rounding down. Never widen a stop or round up to meet a minimum.

| Optimistic fee-only example | ₹1,000 | ₹2,000 |
|---|---:|---:|
| Intended loss budget | ₹5 | ₹10 |
| Smallest qualifying stop at C = 1.18% | 4.72% | 4.72% |
| Approximate maximum notional before rounding | ₹84.75 | ₹169.49 |
| Maximum exposure as share of equity | 8.5% | 8.5% |

The 8.5% figure applies only to this fee-only example. The 20% cap remains a separate guard. Measure affordability on closed daily decision times after warm-up. Require at least two pairs each to admit a risk-sized trade at 20% or more of scheduled decision times in the primary book. Missing samples count as refusals. Coverage failure takes precedence over an affordability failure.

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

Freeze an economically meaningful effect **δ = 0.01% per calendar day** on total equity after trading and operating costs, before income tax. This proposed minimum equals ₹0.20/day or ₹73 per 365 days on ₹2,000 using simple returns. It is a low pilot hurdle. Report annualized rupees, compounded terminal wealth separately and the implied hurdle in trade R using expected annual cycles and mean planned rupee risk. If either denominator is zero, report unavailable.

For each reference and horizon H in 365, 548 and 730 days, simulate 10,000 seeded paths of H daily portfolio returns by resampling contiguous 14-day blocks of centered returns, trimming the final block. Include idle days. Estimate one-sided power against zero by comparing means shifted by δ with the 95th percentile of unshifted means. Publish sensitivity at 7 and 28 days and the minimum detectable effect at 80% power. This planning approximation does not estimate the probability of clearing every R3 gate. Flag degenerate or incomplete samples and disclose dependence on assumed future conditions.

### 5.5 Decision at week eight

1. Missing rights, insufficient coverage or unavailable required evidence yields R1. Fix collection or stop. A measured affordability failure ends this INR experiment.
2. For each reference find the shortest H with at least 80% modeled power and at least 30 expected cycles. If any qualify, unlock selection with the shortest feasible H as the planning floor. Report all three results. A single failure cannot veto the market.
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
- Maximum drawdown at most 5%.
- Entry filter C ≤ 0.25 × S respected on every entry.
- Robust to the random-blackout stress, delayed fills, nearby parameters and data loss. Report fragile results.

- Before any tests, freeze stress settings. Use 100 seeded blackout schedules, a one-bar entry delay, adjacent allowed lookbacks and a separate 5% missing-execution-data test. Require positive aggregate net results for at least 90% of stochastic runs per stress and a majority of available neighbors, a positive delayed result and no risk-control violation. For the missing-execution stress, suppress simulated execution opportunities on 5% of days while retaining closed signal bars. Missing signal bars in normal operation block entries until warm-up is restored. If the test produces no evaluable observations, mark it inconclusive.

### False discovery controls

Register the three references before Stage 2. Keep the remaining 197 versions, including any manual variants, inside the same family. Lock the candidate list before inspecting candidate validation results. Log any earlier exposure to reference outcomes. Never count previously inspected windows as independent confirmation.

Use seeded randomized non-overlapping entry schedules matched on asset, entry regime, pre-trade risk budget, eligibility and maximum holding period. Sample from decision times eligible before applying the candidate signal. Replay chronologically with the original stop, signal exits, sizing and re-entry rules. Skip entries while occupied. Never match on realized duration, subsequent returns or future liquidity. Report differences in actual exposure and frequency. The test evaluates timing relative to eligible alternatives. Compare mean daily net returns. Use [the plus-one estimate](https://pubmed.ncbi.nlm.nih.gov/21044043/) with ties counted as exceedances. For 99,999 draws report raw p and adjusted p = min(1, 200 × raw p). A raw p of 0.10 is a diagnostic only. Require adjusted p ≤ 0.05 for selection. With 100,000 in the denominator this permits at most 24 exceedances. Stop computing a candidate early at exceedance 25 only if labeled failed with a lower bound on p. Validate schedule diversity and matching assumptions. Invalid randomizations yield R1.

Report survivor counts and performance by family. Compare the winning worst-window score with the distribution of the best score from 1,000 seeded placebo campaigns using the same eligible randomization rules, candidate count and ranking, retaining shared market dates across candidates. This comparison diagnoses selection bias and is not a second significance claim. Keep joint dependence limitations visible. If historical timing assumptions are unreliable, report that prominently.

**Freeze at most one survivor** by highest worst-window net return, breaking ties by lower turnover, then version hash. If no candidate survives, close the campaign and record why. Do not loosen screens to find one.

---

## 7. Stage 4: forward evidence

One frozen finalist, one isolated primary book, ₹1,000 as a scaling replay. Run for the committed horizon H. Perform **one scheduled terminal assessment**:

- One-sided 95% lower bound from 10,000 moving-block bootstrap replicates with the frozen 14-day block length.
- Count operating costs and idle days.
- Rolling 90-day monitoring is for safety only. Never promote early, extend until significant, or reuse seen dates.
- New attempts need new dates and an updated campaign record. Report the number of attempts and restrict conclusions to this test.

Use arithmetic daily changes in marked equity divided by prior equity, net of trading costs and assigned recurring expenses. Freeze the allocation of research and operating costs before observation. Show standalone and incremental results. Include startup costs once in the standalone view. The standalone result governs eligibility. Require complete daily marks and records of all decision times. Missing evidence cannot be replaced with an invented zero. Predeclare a simulated liquidation at the horizon with normal execution rules. If it cannot fill, report unresolved exposure.

**Expense boundary.** Include direct data subscriptions, dedicated hosting, metered compute, incremental electricity and mandatory external services needed to reproduce and operate the frozen rule. Charge one-time setup and campaign research outlays once on day one. Accrue recurring charges daily and usage charges on consumption. Exclude pre-existing hardware, sunk general software development, owner time and unrelated optional experiments from the gate and show their known costs separately. Use actual incremental costs in rupees with a frozen estimation method. Unknown material expenses prevent R3. Maintain a trading ledger for market risk and a reconciled standalone return series for economic evaluation. External overhead reduces standalone returns, never simulated exchange cash. Apply daily and peak trading halts to marked trading equity. Show standalone drawdown separately.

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

## 8. Fills, accounting and survival

- Decimal arithmetic. At the first complete book at least two seconds after a decision, walk asks to buy and bids to sell. Reject crossed books, snapshots older than ten seconds and insufficient depth. Cancel an unfilled entry after 30 seconds.
- Monitor stops between bars using executable bids. Retry protective exits on fresh data and log unresolved exposure and gaps. Never invent a fill during an outage.
- Mark equity at executable liquidation value less exit costs. Unknown marks freeze entries and invalidate affected evidence.
- One position per isolated book. Stop new entries at a 1% UTC daily loss or 5% peak drawdown. Reset only the daily limit at midnight UTC. Retire a drawdown-breached run. Protective exits stay enabled during halts. Gaps can exceed intended risk. Persist manual halts across restart.
- Show gross, net after fees, cash available, withholding reserve, operating costs and illustrative after-tax results separately. For sensitivity only, reserve 1% of gross sales as unavailable cash and model 30% on positive gross realized gains with no loss offsets. Reconcile withholding against scenario liability without double counting. Verify these tax rules with a CA before relying on them.
- Operating costs are counted once globally and as a standalone burden per size.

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
| One reference fails, another qualifies | Report both and allow selection if affordability passes |
| 40 completed cycles in 365 days with early exits | Project 40 annual cycles |
| 24 versus 25 exceedances in 99,999 draws | Adjusted p = 0.050 versus 0.052 |
| Mean 0.006% daily, positive lower bound, otherwise adequate | Statistical pass, economic rejection |
| Mean 0.012% daily, nonpositive lower bound, other checks pass | R2 |
| Both verdicts pass but only 29 cycles | R1 |
| Any request above remaining GPT cap | Deny before sending |

## 10. Defaults and open evidence

The proposed defaults are ₹2,000 primary capital, δ of 0.01% daily, ₹0 paid API budget and research-only USDT fallback. Approval freezes these for the initial campaign. No deposit rate is required. Confirm venue rights, charges, market minimums, historical coverage and the tax scenario before relying on them. A new active market, paid calls and any real-money pilot remain outside this approval.

## 11. Deferred

GUI, cloud deployment, other active markets, MCP, and any real-money pilot.
