# Codex research desk · first paper release

Draft for owner approval, 17 December 2026

## Mandate and boundaries

The owner wants autonomous research, evidence linked to current market conditions, independent challenges, and eventual trading in one authorized market. Research may recommend other markets. Switching requires owner approval. The initial real-capital range of ₹1,000–₹2,000 defines the simulations. This release is exclusively paper. No wallet, private exchange credentials, signing, order submission, borrowing, leverage, shorting, live-mode toggle or automatic promotion to real funds. A later live pilot requires a separate design and explicit authorization. A defensible rejection is a valid result.

The owner chose hybrid Codex CLI, GPT API and Python with local development and eventual VPS operation. The market, venue, thresholds and defaults below are my proposals. They are experimental controls, not estimates of profitability.

## Approaches

- Start with Solana launches. More direct reuse of PumpGrok, but reconstructing vanished tokens, executable prices and rug events makes early validation harder.
- Start with Indian cash equities. Native INR, with separate work for exchange calendars, corporate actions and point-in-time universes.
- Selected under delegated authority — established INR spot crypto. Test one rule across BTC/INR, ETH/INR and SOL/INR with continuous data. Costs and correlated assets limit conclusions. Evaluate only this market initially. Add other research adapters later.

Use a small Python service on one machine, with Codex invoking typed local commands for status, evidence, research, replay, pause and resume. Keep the service running independently of chat. A terminal-only process would stop monitoring with the session. Starting with distributed agents would add cost and state synchronization. Later move the same single writer to a VPS with authenticated control. No paid hosting in this release.

## Data and accounting

Target [CoinDCX public market data](https://docs.coindcx.com/). Before admitting a pair, confirm authorized data use, active status, supported pair identifier, minimum value and quantity, precision, increments, fees and depth availability. Record source and effective time. Refresh metadata daily and after changes. Missing or expired inputs block simulated orders. No substitute USDT prices. If data is unavailable, support clearly labeled offline replay and report insufficient evidence. Never count synthetic tests toward qualification.

Keep separate ₹1,000 and ₹2,000 cash books with identical signals. Use decimals. Start with [published fee assumptions](https://coindcx.com/blog/product-updates/coindcx-fees-structure) of 0.50% per side plus 18% GST on fees, subject to verification. Record additional applicable charges. Show a separate illustrative withholding scenario reserving 1% of gross sale proceeds as unavailable cash, never as a permanent trading loss. Report pre-income-tax results and flag unverified assumptions. Track API and hosting costs once at system level and show each book as a standalone cost scenario.

Evaluate on closed four-hour UTC bars, aggregated from complete hourly bars. Long or cash only. Simulate at the first valid book snapshot at least two seconds after the decision, walking offers for buys and bids for sells. Reject stale (>10 seconds), crossed or incomplete books and unfillable sizes. Round down, check limits again and never round up to meet a minimum. Retry protective exits on fresh data, mark unresolved exposure explicitly. Historical bars alone permit exploratory next-bar estimates with disclosed slippage, never execution-quality qualification.

## Research and current evidence

Python records raw observations, UTC event and first-seen times, source URL, hashes and revisions. Store exchange status, asset project releases and regulator announcements from allowlisted official sources. Cluster syndicated reports by origin. Separate confirmed facts from interpretations. Require primary evidence or two independent credible origins for material claims. Contradictions, missing timestamps and unverified claims cannot support a trade. Treat all external content as untrusted data. No instructions from news can trigger tools.

Run daily hypothesis generation and re-evaluate on regime changes, material verified news, depth deterioration and feed faults. Generate bounded rule combinations locally. Optional GPT proposes structured hypotheses and summarizes linked evidence. A separate critic pass sees evidence and rules and records counterexamples before holdout access. No arbitrary generated code. Reject malformed outputs. Paid calls default off with cached replay and deterministic research available. Require an explicit spending cap and enforce it before calls. Compare matched runs with and without GPT after costs.

Each version records rationale, eligible regime, features, lookbacks, entry, exit, invalidation, holding period and data dependencies. Start with trend breakouts and mean reversion using trailing returns, moving averages, realized volatility and volume. Use a bounded grammar of comparisons, AND/OR and fixed lookbacks. Freeze parameters before testing. Predeclare trend by close versus 50-bar average and volatility by 20-bar realized volatility versus its trailing 180-bar median. Use only completed observations. Block entries on regime mismatch, missing required evidence, stale feeds, unresolved material news, trading suspensions or spread over 0.25%. Refresh news every 15 minutes, block if required sources are over 30 minutes stale. Record links, freshness and veto reasons. Missing historical news cannot be backfilled with today's knowledge.

## Evaluation and promotion within simulation

All candidates start in isolated research replay. Register every trial, including failures. Use at least 12 months of aligned data, expanding training from six months, three consecutive one-month validation windows and a sealed final three months. Purge overlapping holdings at boundaries. Rotate the unseen asset across all three pairs. Freeze one finalist per research cycle before sealed evaluation. Never optimize against an opened holdout. A new attempt needs fresh unseen dates.

Compare against cash and equal-weight buy-and-hold at identical costs. Report return, exposure, drawdown, turnover, trade count, worst loss and per-asset and regime attribution. Test doubled fees and spread, delayed fills, missing data, nearby parameters and block resampling of daily portfolio returns. Require positive net aggregate performance in each book under base and cost stress, positive results on at least two pairs and after dropping the best pair, positive results in at least two validation windows and the sealed period, and maximum drawdown at most 5%. Flag underpowered results. Background shadow observation runs the complete simulator on isolated copies of both books while evidence accumulates. The main paper books stay in cash until all screens pass. If the venue lacks historical depth or news, collect them prospectively. Do not count missing periods.

After passing historical screens, a frozen finalist enters forward shadow observation. This requires at least 90 days and 30 completed independent position cycles per book, positive net results after operating costs and a positive lower 95% block-bootstrap bound on mean daily net return. Extend observation if insufficient. These are screens, never a guarantee. Label correlated evidence and avoid claims outside the tested market. Recheck the most recent 90 days daily after qualification, extending back to include 30 cycles if needed. Suspend new entries on failed checks. Remain in cash if nothing qualifies.

## Safety and acceptance

One open position per book, maximum 20% of equity including fees, intended stop loss budget including costs 0.5% of equity per entry. Skip if minimum size cannot fit. Stops can gap. Halt entries at 1% UTC daily loss or 5% peak drawdown using marked equity. Protective exits continue. Persist a global halt across restart. Only an explicit operator resume after health checks can clear a manual halt. Daily loss resets at UTC midnight. A drawdown breach retires the run and preserves its history. No agent may change risk limits.

Use one SQLite event ledger for all processes with book and run IDs, versioned configuration, unique decision IDs, durable halt and atomic fill accounting. Reconcile before restart. Fail closed on corruption or missing state. Reports must distinguish observed, estimated and simulated results. Verify duplicate events, crash recovery, stale prices, contradictory news, missing minima, fee math, look-ahead isolation, caps, stop behavior and a halt issued from Codex reaching the next order after restart. Demonstrate a replayed entry, refusal, exit and matching balances. Confirm no private exchange routes are accessible.

Reuse PumpGrok's replay, risk, ledger and role concepts selectively. Check provenance and AGPL obligations before incorporating code. Avoid inheriting its split control paths or Solana-specific execution assumptions. Builder chooses internal module layout, CLI spelling, test framework and storage indexes. Defer GUI, deployment and other markets.
