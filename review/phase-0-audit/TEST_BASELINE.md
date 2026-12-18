# Offline verification baseline

18 December 2026 · Linux x86_64, Python 3.12.3, SQLite 3.45.1, GCC 13.3.0, 8 visible processors.

**All 39 tests passed together in 61.725 seconds with temporary Unix socket access.** Campaign 13, dashboard 2, engine 14, horizon 2, ledger 8. No skips. The earlier sandboxed run completed 39 in 67.979 seconds with one failure. The desk subprocess reported errno 1 and exited before printing ready at tests/test_ledger.py:118. Repeating the full suite with permission for the local service test resolved the failure. Neither run changed project code.

## Source identity and reproduction

Git could not resolve HEAD in the supplied workspace. The SHA-256 digest of the sorted file checksum manifest of the isolated input set was `ac01987dc4dbe3d3fef9b4520339f5cffccdd1cf827c2c64a8bb493feafecfa4` across 87 regular files. This includes saved synthetic data and excludes bytecode. The manifest also matched the original files. This identifies the tested snapshot but cannot establish commit provenance.

From the repository root on Linux, use a clean directory and the following equivalent commands. The ledger service test needs permission to create and bind a temporary Unix domain socket. Capture tests reject the empty policy before the request path. Dashboard status uses a mock. No project secrets or user environment are required.

```sh
work=$(mktemp -d)
mkdir "$work/review"
cp -r campaign desk dashboard deploy tests "$work/"
cp -r review/synthetic-v33 "$work/review/"
cd "$work"
find . -type f ! -path '*/__pycache__/*' | LC_ALL=C sort | xargs sha256sum | sha256sum
env -i PATH=/usr/bin:/bin HOME="$PWD" PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
```

The standalone dashboard regenerated with `python3 -B -m dashboard --export` and a temporary output path matched PaperDesk.html byte for byte. SHA-256 was `c70af7da99f90543773d8a7694de3251f66da473662b08b1884794a83bccaacf`.

## Additional offline probes

These checks are separate from the 39 unit tests. Run the following Python in the isolated directory. F1 supplies the book stream and checks freshness only. F2 substitutes a constant cost to isolate retention. F5 uses an in-memory registry and a local fixture, with no model or HTTP request.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from campaign import capture
from campaign.intelligence import Registry, refresh
from campaign.rolling import Trailing
from desk.fixtures import digest, encode
from desk.market import PAIRS, D, check_book, Refused

p = PAIRS[0]
for sec in (1, 49, 55):
    def records():
        yield p, dict(kind='rules', tick=D(1))
        for i in range(1440):
            t = 60000*i + sec*1000
            data = dict(bids={'99':'1'}, asks={'100':'1'}, timestamp=t-100)
            yield p, capture.normalize('book', p, data, t, {'uncertainty_ms':250}, i)
    with patch.object(capture, 'records', return_value=records()):
        good = 0
        for b, r in capture.measured(None, None, 0):
            try:
                check_book(b, b['now'], None, r)
                good += 1
            except Refused:
                pass
        print(sec, good)

q = Trailing()
with patch('campaign.rolling.measure', return_value=D(1)):
    for i in [*range(1368), 43201]:
        q.add(dict(received=i*60000, pair=p), {})
    print(q.days[p])

with TemporaryDirectory() as d:
    reg = Registry(':memory:')
    path = Path(d)/(digest('venue')+'.json')
    notice = dict(pair='BTC/INR', direction=-1, claim='suspension',
                  origin='venue', url='fixture')
    path.write_text(encode(dict(received=0, success=True, notices=[notice])))
    for t in (0, 1800000, 1800001, 2400000):
        print(t, refresh(reg, Path(d), dict(venue=True), t))
    reg.db.close()
```

Observed F1 counts were 0, 0 and 1,440. F2 produced day 0 count 1,367 and day 30 count 1. F5 returned success true, true, false, false and unresolved false at all four timestamps. The downstream grace period is a code trace, not a simulated trade.
