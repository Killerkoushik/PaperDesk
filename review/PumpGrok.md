# PumpGrok and Codex CLI feasibility review

[Snapshot 23790062](https://github.com/swcstudiospace/PumpGrok/tree/23790062a48abbe0db22268b2ddc19cd87877c04) · 17 December 2026

**Recommendation — reuse the Python runtime for a paper desk.** Codex can provide the operator interface. A full port of all ten roles and replacement of the model provider are separate decisions.

## Evidence and limits

The recursive Git tree was complete. All 1,930 file contents matched the corresponding Git blob hashes. The automated pass scanned 274,251 lines across 1,929 text files, parsed 973 Python files and indexed 9,250 function and method definitions including tests and nested functions. The single JPEG was visually inspected at reduced size. The inventory counts repeated files by path.

The accompanying inventory.tsv lists paths, hashes, byte and line counts, potential review markers and headings or top-level symbols. Markers include comments and test fixtures and are not confirmed bugs. definitions.tsv lists Python source ranges, first docstring lines and syntactic calls and branches. Nested code is included in enclosing function counts. These are navigation aids. Only selected paths received close semantic review. No claim of exhaustive understanding, successful test execution, profitability or operational safety follows from these checks. The environment had Python 3.12 and Codex CLI 0.178.0 but lacked uv and pytest. No software was installed or run from the upstream project.

## What a Codex operator would control

All paths below refer to the pinned snapshot.

- **Live data and paper fills.** src/pumpgrok/cli/verbs_ops.py routes live serve to datafeed/feed_loop.py. Its trading handler feeds curve prices to the strategy runtime, routes intents and calls the root paper adapter. The default breakout parameter is 100 basis points. strategies/momentum_breakout.py tracks the lowest observed price per mint and fires once per instance. It marks a mint fired before downstream acceptance. A rejected first intent may therefore consume its opportunity. Size derives from the configured paper budget. tests/datafeed/test_serve_trading.py contains cases for refusals, fills, exits and stale positions.
- **Different commands have different capabilities.** cli/verbs_state.py returns unavailable for direct paper buy and sell after authorization and size checks. The run path supports recorded datasets. The live-data serve path above is distinct. The gateway registers its own paper tools. A single “trading enabled” label would mislead the operator.
- **State and emergency control.** ledger/paths.py distinguishes var/ledger.sqlite and var/live-serve/ledger.sqlite. The gateway defaults to the former, with its latch under var/desk. supervisor/live_paper.py builds the live-data risk engine with a latch under the supplied data directory, normally var/live-serve. feed_loop.py reads operator autonomy at startup. Test the actual paths and process behavior before claiming that a Codex report, halt or policy change covers a running session.
- **Agent roles.** agents/, skills/, prompts/ and prompts-assembled/ describe role behavior. hermes/ and its cron scripts assume another host. The Python supervisor has heartbeat and restart logic. The live-data trading loop does not require ten model votes per tick. Keep the deterministic path independent of interactive chat latency.
- **Models and tools.** services/desk-gateway/src/desk_gateway/server.py uses per-seat bearer authentication and a restricted tool registry. It advertises MCP 2024-11-05. The installed CLI supports Streamable HTTP and bearer-token environment variables. Test initialization, listing and a benign read, then verify a cross-role call is denied. Keep credentials isolated. src/pumpgrok/grok/transport.py defines xAI and replay transports. supervisor/event_desk.py falls back to replay when no transport is injected. Connecting tools does not change the model provider.
- **Execution boundary.** services/desk-signer/src/desk_signer/transport.py defaults to RefusingTransport. The existence of a signer and live preconditions does not establish a working production sender. Exclude signing and real funds from the initial integration.
- **Reuse.** The root package declares AGPL-3.0-only. Preserve provenance and review LICENSE and component notices before redistribution or hosting.

## Decisive demonstration

Use a recorded market sequence. Have Codex identify the active session, explain an entry and a refusal from ledger evidence, and reconcile a simulated exit against the same session. Trigger a halt through the proposed operator interface and show that the next otherwise eligible entry is blocked in the trading process. Repeat after restart. This would establish useful control independently of trading performance.

[Codex MCP documentation](https://developers.openai.com/codex/mcp/) · [Codex skills documentation](https://developers.openai.com/codex/skills/) · [MCP transport version change](https://modelcontextprotocol.io/specification/2025-03-26/basic/transports)
