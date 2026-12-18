# Codex research desk v3 · Paper trading

17 December 2026 · Design for owner approval · Supersedes the v1 draft and the supplied v2 proposal upon approval

**Can a repeatable rule earn more than cash after realistic costs on ₹2,000?** The first release must be able to answer “inconclusive” or “infeasible” and show why. A functioning simulator is valuable even if no strategy passes. No real funds can move.

## 1. Mandate and decisions

The owner wants autonomous strategy discovery, verified evidence about present conditions, independent challenge and the freedom to choose one active market. The owner chose Codex CLI, Python and optional paid GPT, local first and VPS later. The owner authorized paper trading only. The following venue, sample sizes and thresholds are design decisions for experiments. They do not predict returns.

| Approach considered | Trade-off | Decision |
|---|---|---|
| Adapt the entire PumpGrok Solana desk | Faster reuse of launch-specific logic, weak fit for INR accounting and limited historical depth | Reuse selected concepts only |
| Build the simulator and stop there | Validates engineering but cannot address the owner's investment question | Keep as a useful fallback |
| Build the simulator, then search for evidence only after costs pass | May stop early or need long observation, keeps implausible trades out of research | Selected under delegated authority |

Use one ₹2,000 primary book. Replay the same intents independently at ₹1,000 to measure rounding, minimums and cost effects. Never count that replay as a second experiment. Report a separate affordability verdict for each size. Start with BTC/INR, ETH/INR and SOL/INR spot as a single correlated market. Daily UTC decisions are primary. Four-hour decisions are a separate exploratory comparison. If INR fails, research USDT pairs with separate data and both conversion legs. Changing the active market needs owner approval.

## 2. Two divisions and one control path

**Research** runs daily and on market, liquidity and news changes. It can generate hypotheses, attempt to disprove them and replay isolated books. It cannot change the active version, risk limits, account state or halt status. A separate validation process reads frozen inputs and alone issues a version-specific eligibility record. It rechecks all criteria from evidence rather than trusting researcher summaries.

**Paper execution** runs in a local Python service independent of the Codex session. It accepts only the frozen version authorized for that run. Unqualified candidates run in isolated simulation. The primary operational book stays in cash until R3. A later R3 paper deployment starts a fresh run with the same frozen policy. No wallet, exchange secrets, private endpoints, signer, withdrawals, leverage, shorting, live toggle or automatic transition to real funds. A real pilot would require separate design and explicit approval.

**Control** uses typed local commands for status, evidence, research, replay, pause and resume. Restrict writes to the service. Require direct operator confirmation outside model control to resume a manual halt. Keep Codex read-only by default except for requesting research and halting entries. No generic shell or SQL tool in the research worker. Run the service and its state under a separate OS identity from the agent. A local authenticated interface is sufficient. Defer MCP and VPS until one local control path passes restart tests.

**State** lives in a single-writer SQLite ledger. Atomic transactions bind run, book, strategy hash, input digest, decision ID, reason, cash, inventory, fees and halt state. Unique IDs prevent duplicate fills. Serialize halt and fill commits and recheck the halt inside each entry transaction. Reconcile before restart. Corrupt or missing state locks entries. Keep restorable snapshots and verify recovery by replay. A read-only market collector writes immutable timestamped files with hashes outside the ledger. Record code digest, configuration, dependencies, random seed and source manifest. Compare canonical event streams on replay, excluding wall-clock diagnostics.

## 3. Evidence available at decision time

Check [CoinDCX API terms, particularly §2.3](https://docs.coindcx.com/) for the intended collection, retention and use before enabling ingestion. Public accessibility does not establish permission for third-party sharing. Default to local-only processing. Do not send restricted data or derived research to a model provider. If permission is unclear, use permitted fixtures for engineering and flag the evidence gap. Synthetic results never count toward qualification.

Capture closed hourly candles, UTC daily and four-hour aggregates, book depth, pair status and effective market rules. Record event time, first receipt, revision time, source URL, payload hash and sequence where available. Preserve old revisions. Forward replay uses only information received by the decision timestamp. For historical screens accept an authorized point-in-time archive with independently verifiable publication and revision times. Retain actual download time separately and use the later of original publication and documented availability for that specific revision. Without those timestamps use the archive only for exploratory analysis. Collect missing history prospectively before selecting a finalist. Require complete bars and sufficient warm-up. Backfill gaps only for subsequent decisions. Refresh venue metadata at startup, every 24 hours and on changes. Missing active status, fee tier, minimum value, quantity, increments, precision or depth blocks new entries.

From day one, collect permitted exchange announcements, regulatory releases, project updates, macro releases and available on-chain and liquidity observations. Link claims to original sources. Collapse syndicated copies, flag conflicts and require an authoritative primary source or two independent reliable origins for a material claim. Treat external text as untrusted data. It cannot invoke tools. Distinguish a successful poll with no new notices from a failed poll.

- **Mandatory controls in every run** include venue suspensions, delistings, stale prices and unusable depth. Poll exchange status every 15 minutes. Block entries after 30 minutes without a successful check. Missing historical status makes historical results exploratory.
- **Experimental news veto** blocks new entries for unresolved material events or stale required news feeds in a parallel copy. Record each blocked trade and its counterfactual outcome. The unmodified qualifying run remains isolated. Adopting the veto requires fresh forward dates and a new version. No news-only buy signal.
- **Current regime** uses close versus 50-bar moving average and volatility of 20 trailing log returns versus its trailing 180-value median. Require 220 complete warm-up bars before the evaluation history, more for longer features. Record regime and spread at every decision. Unknown or out-of-scope regimes prevent entry. Reassess on every bar and monitor risk between bars.

## 4. Feasibility before optimization

Verify actual fees and any extra charges before measurement. For illustration, [CoinDCX's published entry tier](https://coindcx.com/blog/product-updates/coindcx-fees-structure) implies 0.50% per side plus 18% GST on the fee. At unchanged prices that is roughly 1.18% round trip before execution costs.

Measure ₹50, ₹75, ₹100, ₹150, ₹200, ₹400 and ₹800, plus actual risk-sized orders. Keep rejected sizes in the denominator. Collect at least 30 complete days, including weekends, with at least 95% of scheduled samples per pair per day. Use one-minute samples for feasibility and request fresh snapshots around actual decisions. Respect authorized rate limits. Report coverage and median and 90th-percentile costs by pair and liquidity regime.

Use fractions throughout. Estimate round-trip cost C from fees plus the buy and sell volume-weighted prices relative to the same midpoint. That includes spread and book impact once. Use trailing 90th-percentile cost at the next larger measured size, or the current estimate if higher. Iterate down to a feasible rounded size. In actual simulation charge observed fills and fees once. Never deduct C again.

Freeze stop distance S at twice the trailing 14-bar mean true range divided by entry reference price. Require C ≤ 0.25 × S. Report sensitivity at 0.15 and 0.35 without choosing the best outcome. Size before rounding is the lesser of 20% of equity including entry charges and 0.5% of equity divided by (S + C). Recheck exact costs, cash, risk and venue limits after rounding down. Never widen a stop or round up to meet a minimum.

| Optimistic fee-only example | ₹1,000 | ₹2,000 |
|---|---:|---:|
| Intended loss budget | ₹5 | ₹10 |
| Smallest qualifying stop at C = 1.18% | 4.72% | 4.72% |
| Approximate maximum notional before rounding | ₹84.75 | ₹169.49 |

Report feasibility per pair including skipped and unavailable decisions. Proceed only when at least two pairs each pass on 20% or more of their decision times. This is a screening heuristic. Insufficient coverage is inconclusive. A failed gate ends this market experiment. Do not silently loosen constraints.

## 5. Research protocol

Before inspecting validation results, register the hypothesis, economic rationale, source requirements, eligible regimes, rules, parameters, exits, maximum holding period, invalidation, costs, seeds and test dates. Track every rejected and failed attempt. Cap one campaign at 200 candidate versions including manual and GPT variants. No resetting the counter on the same validation data.

Generate deterministic trend breakouts and mean reversion rules using returns, volume, price averages and volatility with fixed lookbacks from 5, 10, 20 and 50 bars. Allow bounded comparisons with up to three clauses and AND/OR. No generated executable code. Freeze the search manifest first. An independent critic records contradictory evidence, alternative explanations and likely failure conditions. Maintain a searchable registry of versions, source links, negative findings and retirement reasons.

Use at least 12 aligned months after warm-up, preferably 24 or more. Reserve the last six months as three consecutive two-month walk-forward windows with expanding training. Purge holdings crossing boundaries. No future data in features, costs or universe selection. Break simultaneous ties by lowest estimated cost then symbol. Compare cash, costed equal-weight buy-and-hold and randomized entries matched on exposure, asset, regime and duration. Report benchmark differences, turnover, trade count, drawdown and asset attribution.

Historical screens require positive net aggregate in base and doubled-fee and doubled-spread combined stress, positive results in two of three windows, positive after removing the best asset and rerunning, and drawdown at most 5%. Test delayed fills, nearby parameters and data loss. Report fragile results. Use conservative next-bar estimates where depth is absent. Never label these as observed fills.

For the historical random-entry screen use 99,999 seeded valid randomized schedules per candidate, preserving non-overlap and eligibility. Compare mean daily net returns. Use [(exceedances including ties + 1) / (draws + 1)](https://pubmed.ncbi.nlm.nih.gov/21044043/) and a fixed Bonferroni cutoff of 0.05 / 200 = 0.00025. Validate the randomization assumptions and effective diversity. If valid matched schedules cannot be generated, report inconclusive. This screen is exploratory. Freeze at most one survivor by highest worst-window net return, breaking ties by lower turnover then version hash.

## 6. Forward evidence

The pre-search power report uses a fixed reference rule on the primary book. Buy on a daily close above the previous 20-day high, exit on the protective stop or after ten bars, and apply the same fees, tie-breaks and risk rules. This planning estimate is advisory. A missing reference sample is reported as unavailable. The cost gate and sufficient point-in-time history unlock research. Reserve one of the 200 trial slots for the reference rule.

After freezing the finalist, repeat the analysis using its walk-forward portfolio returns. Before the first unseen observation, publish the minimum detectable effect in mean daily net portfolio return at 80% power. Estimate it by simulating shifted, centered historical daily returns in contiguous 14-day blocks including cash days. For each effect size, estimate power as the fraction of shifted sample means exceeding the 95th percentile of unshifted centered sample means. Use 10,000 seeded simulations, disclose uncertainty and repeat with 7- and 28-day blocks. Set a fixed 365-day observation horizon and require at least 30 completed position cycles. Report feasibility against a predeclared economically meaningful effect of 0.01% net per day as a research threshold. If simulated power to detect the stated effect is below 80% or cannot be estimated, limit the run to observation with an R1 ceiling. No return is promised.

Perform one scheduled terminal assessment. Use a one-sided 95% lower percentile bound from 10,000 moving-block bootstrap replicates with the frozen 14-day block length. Count operating costs and idle days. Keep rolling 90-day monitoring for safety only. Never promote early, extend until significant or reuse seen dates. New attempts require new dates and an updated campaign record. Report the number of attempts and restrict conclusions to this test.

| Result | Decision |
|---|---|
| R0 Rejected | Hard safety breach or adequately powered failure of cost or return screens. Retire the version. |
| R1 Inconclusive | Missing evidence, insufficient cycles, inadequate power or unresolved accounting. Stay in cash. |
| R2 Provisional | Adequate data and positive net result but lower bound at or below zero. No deployment. |
| R3 Paper eligible | All screens passed, lower bound positive, positive illustrative after-tax outcome and no unresolved exposure. No real orders. |

A hard breach means peak drawdown retirement or violation of an enforced control. A correctly triggered daily pause alone is not a hard breach. Safety overrides every level. An otherwise unclassified failed gate is R1 pending investigation. Report the reason for every unmet gate. Track the primary book and small-book suitability separately. No extrapolation to other markets.

## 7. Fills, accounting and survival

Use decimal arithmetic. At the first complete book at least two seconds after a decision, walk asks to buy and bids to sell. Reject crossed books, snapshots older than ten seconds and insufficient depth. Cancel an unfilled entry after 30 seconds. Monitor stops between bars using executable bids. Retry protective exits on fresh data and log unresolved exposure and gaps. Never invent a fill during an outage. Mark equity at executable liquidation value less exit costs. Unknown marks freeze entries and invalidate affected evidence.

One position per isolated book. Stop new entries at a 1% UTC daily loss or 5% peak drawdown. Reset only the daily limit at midnight UTC. Retire a drawdown-breached run. Protective exits remain enabled during halts. Gaps can exceed the intended risk. Persist manual halts across restart.

Show gross, net after fees, cash available, withholding reserve, operating costs and illustrative after-tax results separately. For sensitivity only, reserve 1% of gross sales as unavailable cash and model 30% on positive gross realized gains without loss offsets. Reconcile withholding against the scenario liability without double counting. Verify applicable rules before relying on these assumptions. Report operating costs once globally and as a standalone burden per size.

GPT spending starts at ₹0. Later require an explicit cap, permitted input data and pre-call cost reservation. Compare GPT proposals and critique against deterministic research on identical dates and budgets in isolated books. Never change an active run. Unsupported claims, malformed output or model downtime leave deterministic risk controls intact.

## 8. Delivery and acceptance

1. Demonstrate offline replay with an entry, refusal, exit and exact balances. Test duplicates, crash recovery, halt races, stale feeds, stop gaps, unauthorized resumes, toy future-data leaks and denied private routes.
2. Verify data rights and venue constraints. Publish the coverage, cost, sizing and power report before searching. Test both illustrative sizes and minimum-order failures.
3. Reproduce the trial manifest, null tests and frozen finalist from hashes. Inject a false signal and show validation can reject it. Prove research cannot mutate execution.
4. Run isolated forward observation and news comparisons. Reproduce terminal classification and every refusal from the ledger. Demonstrate restart with an active halt. GPT comparison remains optional.

Use the [PumpGrok review](../../../review/PumpGrok.md) for reusable replay, ledger and risk patterns. Review AGPL provenance before copying code. Leave package layout, CLI spelling, index choices and test framework to the builder. Defer GUI, cloud deployment, other active markets and any real-money pilot.
