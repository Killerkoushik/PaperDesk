# Paper Desk v3.3 · Offline build R2

Extract the ZIP and open **PaperDesk.html** in a browser. No login, server or exchange account is needed. **Monitor** opens the saved synthetic campaign. Choose **Feeds** to inspect the simulated order books, change the fault scenario and check coverage.

This package is for offline research. No service starts when it is extracted. Real collection and deployment remain unapproved. The included deployment templates require a separate operator review. The current [host assessment](review/phase-0-3/REPORT.md) lists the outstanding checks.

## New in R2

Choose **News** for source health, event history, simulated vetoes, and outcome comparisons. The **40 min silence** control demonstrates an unavailable required feed. The static Feeds page still offers eight failure scenarios. For an updating SQLite-backed synthetic monitor, see the [offline operations guide](docs/operations.md). The build leaves the server stopped.

The verification directory includes the [585-day rehearsal](verification/integration.json) and [fault timeline](verification/faults.json). See the [release report](review/phase-0-4/REPORT.md) for scope and limitations.

## Verify the build

Use Linux and Python 3.12.3 for the pinned replay. The full test suite and encrypted backups use Python cryptography (tested with 41.0.7). GCC with OpenMP is required for the statistical engine. The tests use temporary directories and a local Unix socket.

```sh
sha256sum --check --quiet SHA256SUMS
python3 -B -m campaign audit verification/campaign/observation
python3 -B -m unittest -v
```

The new [campaign run](verification/campaign.txt) and [replay](verification/replay.json) belong to this build. The deliberately incomplete observation should return R1. This exercises the refusal rules. The saved dashboard dataset under review/synthetic-v33 comes from the earlier audited version. Its ledger requires the matching baseline sources.

The [test log](verification/tests.txt), [desk demo](verification/desk.txt), [collector checks](verification/collector.txt), [news isolation results](verification/isolation.txt) and [failure drills](verification/drills.json) are included. All use simulated inputs. See [README](README.md) for the detailed operating instructions.

## Rebuild

Run `python3 -B tools/build_offline.py` from the extracted directory with Node.js, Bash and the prerequisites above installed. This reruns the synthetic campaign and test suite before extracting and checking a new ZIP. Pass a new output directory as an argument for subsequent builds. The builder refuses to overwrite a package. Review `tools/offline-inputs.txt` before adding new modules or fixtures. Keep operator files, private data and secrets outside the package.
