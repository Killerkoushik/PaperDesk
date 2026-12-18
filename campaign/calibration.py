"""Repeatable panel-level null checks. Expensive by design, resumable by panel."""
from random import Random
from statistics import mean
from collections import Counter
from desk.market import D
from desk.fixtures import immutable,encode,decode,digest
from .statistics import lower,BLOCKS,binomial_upper
from .rules import Panel
from .selection import screen,choose
from . import example

CASES=('noise','persistent','reversal','cluster','positive')


def terminal_panel(case,seed):
    rng=Random(seed)
    vol=.0007
    x=[]
    for i in range(365):
        if case=='persistent':
            vol=.00015+.8*vol+abs(rng.gauss(0,.00008))
        if case=='cluster' and i not in range(100,114):
            x.append(0.)
            continue
        drift=.0006 if case=='positive' else (.0003*(-1)**(i//20) if case=='reversal' else 0.)
        # Gross drift pays the synthetic round-trip charge under the zero-net null.
        cost=.0002
        x.append(cost+drift+rng.gauss(0,vol)-cost)
    bounds=[lower(x,0,b,seed+b) for b in BLOCKS]
    return all(v is not None and v>0 for v in bounds)


def panel(case,seed,manifest,costs=None):
    p=Panel(example.history(seed,case),example.venue(),costs or example.bands())
    rows=[screen(p,r,manifest['seed'],manifest['exchangeable'],manifest.get('daily',D(0)),manifest.get('setup',D(0))) for r in manifest['candidates']]
    winner=choose(rows)
    return dict(selected=bool(winner),support=terminal_panel(case,seed),
                scores=max(v['worst'] for v in rows),diversity=len({v['worst'] for v in rows}),
                unsupported=sum(v['status']=='exchangeability unresolved' for v in rows))


def run(folder,manifest,costs):
    root=folder/'panels'
    root.mkdir(exist_ok=True)
    lock=encode(dict(manifest=digest(encode(manifest)),costs=costs,
                     cases=CASES,count=1000,tolerance=.07))
    if not (root/'lock').exists():
        immutable(root/'lock',lock)
    if (root/'lock').read_text()!=lock:
        raise ValueError('calibration configuration changed')
    report={}
    for i,case in enumerate(CASES):
        results=[]
        for j in range(1000):
            seed=manifest['seed']+1000*i+j
            path=root/f'{case}-{seed}.json'
            if not path.exists():
                immutable(path,encode(panel(case,seed,manifest,costs)))
            results.append(decode(path.read_text()))
        hits={k:sum(r[k] for r in results) for k in ('selected','support')}
        upper={k:binomial_upper(v,1000) for k,v in hits.items()}
        passed=min(hits.values())>0 if case=='positive' else max(upper.values())<=.07
        report[case]=dict(hits=hits,upper=upper,passed=passed,
                          scores=[v['scores'] for v in results],
                          diversity=mean(v['diversity'] for v in results),
                          unsupported=sum(v['unsupported'] for v in results))
    return dict(cases=report,passed=all(v['passed'] for v in report.values()),
                families=dict(Counter(v['clauses'][0][0] for v in manifest['candidates'])))
