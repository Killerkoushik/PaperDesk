"""Pre-registered triage, with no ability to operate the execution service."""
from itertools import combinations,product
from random import Random
from collections import defaultdict
from statistics import mean
from math import ceil
from desk.engine import DAY
from desk.market import D, PAIRS
from .rules import matches,neighbors
from .history import windows,summarize,replay
from .statistics import adjusted,schedules


def blackout(days,rng,cluster=True):
    wanted=ceil(len(days)*.05)
    result=set()
    while len(result)<wanted:
        i=rng.randrange(len(days))
        for t in days[i:i+(rng.randint(1,3) if cluster else 1)]:
            result.add(t)
            if len(result)==wanted:
                break
    return result


def matched(panel,rule,base,seed,exchangeable):
    strata=defaultdict(list)
    dependent=[]
    for idx,(a,b) in enumerate(panel.windows):
        for p in PAIRS:
            for t in range(a,b,DAY):
                signal=panel.signals[p][t]
                if signal['regime'] in rule['regimes']:
                    strata[idx,p,signal['regime']].append((t,matches(rule,signal)))
    groups=[]
    for (idx,p,regime),v in strata.items():
        count=sum(flag for _,flag in v)
        rate=count/len(v)
        if 0<count<len(v) and len(v)>=12:
            rho=sum((x[1]-rate)*(y[1]-rate) for x,y in zip(v,v[1:]))/(len(v)*rate*(1-rate))
            if abs(rho)>2/len(v)**.5:
                dependent.append([idx,p,regime,rho])
        if count:
            groups.append(([(idx,p,t) for t,_ in v],count))
    space=schedules((len(v),k) for v,k in groups)
    info=dict(space=space,dependence=dependent,justification=exchangeable)
    if space<4000:
        return info|dict(status='insufficient resolution')
    if dependent or not exchangeable:
        return info|dict(status='exchangeability unresolved')
    exact=space<=99999
    rng=Random(seed)
    draws=product(*(combinations(v,k) for v,k in groups)) if exact else (
        [rng.sample(v,k) for v,k in groups] for _ in range(99999))
    hits=ties=0
    distinct=set()
    fill=held=net=D(0)
    for i,schedule in enumerate(draws,1):
        signals=[set() for _ in panel.windows]
        for stratum in schedule:
            for w,p,t in stratum:
                signals[w].add((p,t))
        cases=[replay(panel,a,b,s) for (a,b),s in zip(panel.windows,signals)]
        if not all(c['valid'] for c in cases):
            return info|dict(status='unresolved randomized replay')
        value=sum(v['net'] for v in cases)
        distinct.add(value)
        fill+=sum(len(v['trades']) for v in cases)
        held+=sum(sum(v['exposure'].values()) for v in cases)
        net+=value
        hits+=value>=base['net']
        ties+=value==base['net']
        if hits>=25 and not exact:
            return info|dict(status='rejected',draws=i,hits=hits,ties=ties,
                             adjusted_lower=adjusted(hits),distinct=len(distinct))
    p=adjusted(hits,i,exact)
    return info|dict(status='pass' if p<=D('.05') else 'rejected',exact=exact,
                     draws=i,hits=hits,ties=ties,adjusted=p,distinct=len(distinct),
                     fill_difference=base['cycles']-fill/i,net_difference=base['net']-net/i,
                     exposure_difference=sum(base['exposure'].values())-held/i)


def benchmark(panel):
    total=D(0)
    for a,b in panel.windows:
        for p in PAIRS:
            price=panel.rows[p][a+DAY]['open']
            r=panel.rules[p]
            budget=D(2000)/3
            c=next((v for k,v in panel.costs['base'][p] if k>=budget),None)
            if c is None:
                return None
            qty=(budget/(1+c/2)/price//r['lot'])*r['lot']
            sale=panel.rows[p][b]['close']*qty
            if min(price*qty,sale)<r['minimum'] or qty<r['min_qty']:
                return None
            total+=sale*(1-c/2)-price*qty*(1+c/2)
    return total


def screen(panel,r,seed,exchangeable,daily=D(0),setup=D(0)):
    runs=windows(panel,r)
    base=summarize(runs)
    overhead=setup+base['days']*daily
    standalone=[v['net']-len(v['series'])*daily-(setup if i==0 else 0) for i,v in enumerate(runs)]
    hold=benchmark(panel)
    result=dict(version=r['version'],base=base,worst=min(standalone),
                windows=standalone,overhead=overhead,cash_difference=base['net']-overhead,
                hold_difference=base['net']-hold if hold is not None else None,
                status='rejected')
    def ok(s):
        return s['net']>overhead and s['valid'] and s['drawdown']<D('.05')
    if not ok(base) or sum(v>0 for v in standalone)<2 or hold is None:
        return result|dict(reason='base, benchmark or windows')
    for label,opts in [('repriced',dict(mode='stress')),
                       ('drop_best',dict(omit=max(base['assets'],key=base['assets'].get))),
                       ('delayed',dict(delay=1))]:
        stats=summarize(windows(panel,r,**opts))
        result[label]=stats
        if not ok(stats):
            return result|dict(reason=label)
    near=[ok(summarize(windows(panel,n))) for n in neighbors(r)]
    if sum(near)<=len(near)/2:
        return result|dict(reason='neighbors')
    days=list(range(panel.edges[0],panel.end,DAY))
    for key in ('blackout','missing'):
        passed=0
        for j in range(100):
            removed=blackout(days,Random(seed+j),key=='blackout')
            stats=summarize(windows(panel,r,**{key:removed}))
            if stats['drawdown']>=D('.05'):
                return result|dict(reason=key+' risk or missing boundary')
            passed+=ok(stats)
        result[key]=passed
        if passed<90:
            return result|dict(reason=key)
    null=matched(panel,r,base,seed,exchangeable)
    return result|dict(null=null,status=null['status'],reason='matched entries')


def choose(results):
    survivors=[v for v in results if v['status']=='pass']
    if survivors:
        return min(survivors,key=lambda v:(-v['worst'],v['base']['turnover'],v['version']))['version']
    return None
