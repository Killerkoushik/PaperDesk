"""Content-addressed evidence. The operator and validator use separate directories."""
from pathlib import Path
from desk.fixtures import encode,decode,digest,immutable
from desk.market import D,PAIRS
from .rules import Panel,manifest,rule
from .history import reference
from .feasibility import calculate
from .power import compile_engine,plan,estimate
from .statistics import floor
from .selection import screen,choose
import sys
import os


def fingerprint():
    root=Path(__file__).resolve().parent
    files=sorted(list(root.glob('*.py'))+list(root.glob('*.c'))+list((root.parent/'desk').glob('*.py')))
    return digest(encode([sys.version]+[digest(f.read_text()) for f in files]))


def write(folder,name,value):
    raw=encode(value)
    immutable(folder/(name+'.json'),raw)
    return digest(raw)


def read(folder,name):
    return decode((folder/(name+'.json')).read_text())


def register(folder,bars,rules,start,*,synthetic=True,rights=None,exchangeable='',seed=33,
             setup=D(0),daily=D(0),custom=()):
    from desk.market import validate
    for pair in PAIRS:
        validate(rules[pair],rules[pair]['received'])
        if rules[pair]['pair']!=pair:
            raise ValueError('wrong venue rules')
    candidates=manifest()+[rule(r['clauses'],r['join']) for r in custom]
    if len(candidates)>200 or len(set(r['version'] for r in candidates))!=len(candidates):
        raise ValueError('duplicate rule or trial cap')
    if min(setup,daily)<0:
        raise ValueError('negative expenses')
    folder.mkdir(mode=0o700)
    data=write(folder,'history',bars)
    write(folder,'manifest',dict(history=data,code=fingerprint(),rules=rules,start=start,seed=seed,
          candidates=candidates,unused=200-len(candidates),setup=setup,daily=daily,
          synthetic=synthetic,rights=rights,exchangeable=exchangeable,
          assumptions='active venue, frozen full-period p90 costs, no news history',
          stress=dict(draws=100,missing=.05,delay=1,blackout=.05,neighbors='adjacent'),
          validation='final six months, three equal calendar windows',training='expanding',
          sources=['closed UTC candles','full depth','verified fees and rules']))


def inputs(folder):
    m=read(folder,'manifest')
    if fingerprint()!=m['code'] or digest((folder/'history.json').read_text())!=m['history']:
        raise ValueError('changed campaign inputs')
    if not m['synthetic'] and not m['rights']:
        raise ValueError('data use not verified')
    return m,read(folder,'history')


def measure(folder,samples,extra=None):
    m,bars=inputs(folder)
    panel=Panel(bars,m['rules'],{})
    stops={(p,t):v['stop'] for p,rows in panel.signals.items() for t,v in rows.items()}
    if extra:
        from .rules import indicators
        for p in PAIRS:
            rows=bars[p]+[r for r in extra[p] if r['event']>bars[p][-1]['event']]
            stops.update({(p,t):v['stop'] for t,v in indicators(rows).items()})
    result=calculate(samples,m['start'],stops)
    result.update(synthetic=m['synthetic'],manifest=digest(encode(m)))
    write(folder,'measurement',result)
    return result


def recover_panel(folder):
    m,bars=inputs(folder)
    measured=read(folder,'measurement')
    if measured['manifest']!=digest(encode(m)) or measured['books']['2000']['verdict']!='pass':
        raise ValueError('missing registration or failed primary gate')
    return m,Panel(bars,m['rules'],measured['costs'])


def references(folder):
    m,panel=recover_panel(folder)
    results=[reference(panel,r,m['daily'],m['setup']) for r in m['candidates'][:3]]
    write(folder,'references',results)
    return results


def power(folder,refs,name='power',minimum=365):
    m,_=recover_panel(folder)
    engine=compile_engine()
    paths={}
    for item in refs:
        series=sum(item['windows'],[])
        benchmark=estimate(engine,series,365,14,m['setup']/2000,m['seed'],benchmark=True)
        print('Benchmark',benchmark,flush=True)
        paths[item['rule']['version']]=plan(engine,item['windows'],item['frequency'],
                                        m['setup'],D(2000),m['seed'],folder/'cache')
    report=dict(curves=paths,horizon=floor(paths.values(),minimum),synthetic=m['synthetic'])
    write(folder,name,report)
    return report


def select(folder):
    m,panel=recover_panel(folder)
    report=read(folder,'power')
    if not report['horizon'] or not (folder/'references.json').exists():
        raise ValueError('power prerequisite failed')
    if not m['synthetic'] and read(folder,'decision')['action']!='proceed':
        raise ValueError('selection not approved')
    results=[]
    for r in m['candidates']:
        try:
            result=screen(panel,r,m['seed'],m['exchangeable'],m['daily'],m['setup'])
        except (ValueError,ArithmeticError) as exc:
            result=dict(version=r['version'],status='failed',reason=str(exc))
        results.append(result)
    winner=choose(results)
    write(folder,'selection',dict(results=results,winner=winner,
          closed=winner is None,manifest=digest(encode(m))))
    if winner:
        r=next(v for v in m['candidates'] if v['version']==winner)
        power(folder,[reference(panel,r,m['daily'],m['setup'])],'final_power',report['horizon'])
    return winner
