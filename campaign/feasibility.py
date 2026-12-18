"""Thirty consecutive UTC days. Missing samples never leave the denominator."""
from collections import Counter,defaultdict
from statistics import median
from math import ceil
from desk.market import D, PAIRS, leg, midpoint, check_book, validate, size, Refused
from desk.engine import DAY

SIZES=(50,75,100,150,200,400,800)
MINUTE=60000


def stress(book,r):
    half=(book['asks'][0][0]-book['bids'][0][0])/2
    tick=r['tick']
    shift=((half/tick).to_integral_value(rounding='ROUND_CEILING'))*tick
    shifted={side:[(p+sign*shift,q) for p,q in book[side]]
             for side,sign in [('bids',-1),('asks',1)]}
    if shifted['bids'][-1][0]<=0:
        raise Refused('stress depth')
    return book|shifted,r|dict(fee=2*r['fee'])


def measure(b,r,amount):
    mid=midpoint(b)
    q=(D(amount)/mid//r['lot'])*r['lot']
    buy,fee=leg(b['asks'],q,r)
    sale,out=leg(b['bids'],q,r)
    return (buy+fee-sale+out)/(q*mid)


def summary(values):
    if not values:
        return dict(count=0)
    v=sorted(values)
    return dict(count=len(v),median=median(v),p90=v[ceil(len(v)*.9)-1])


def gate(counts):
    return sorted(p for p in PAIRS if all(counts.get((p,k),0)>=6 for k in ('base','stress')))


def validate_status(r,pair,now):
    # Combined metadata from older fixtures is timed at its own receipt.
    status=r.get('status',r)
    if (pair!=r['pair'] or status.get('pair')!=pair or status.get('active') is not True
            or not 0<=now-status['received']<=1800000):
        raise Refused('status stale or suspended')


def calculate(samples,start,stops):
    if start%DAY:
        raise ValueError('interval must start at UTC midnight')
    coverage={p:[0]*30 for p in PAIRS}
    tables=defaultdict(list)
    refusals=Counter()
    decisions={}
    seen=set()
    latest={}
    cache={}
    for b,r in samples:
        pair=b['pair']
        now=b['now']
        slot=(now-start)//MINUTE
        if pair not in PAIRS or not 0<=slot<43200 or (pair,slot) in seen:
            continue
        try:
            validate(r,now)
            validate_status(r,pair,now)
            latest[pair]=check_book(b,now,latest.get(pair),r)
        except Refused as exc:
            refusals[str(exc)]+=1
            continue
        seen.add((pair,slot))
        coverage[pair][slot//1440]+=1
        if slot%1440==0 and now==start+slot*MINUTE:
            decisions[pair,slot//1440]=b,r
        liquidity='tight' if (b['asks'][0][0]-b['bids'][0][0])/midpoint(b)<=D('.001') else 'wide'
        key=(pair,tuple(map(tuple,b['asks'])),tuple(map(tuple,b['bids'])),
             *(r[k] for k in ('lot','fee','fee_step','min_qty','minimum','tick')))
        if key not in cache:
            if len(cache)>512:
                cache.clear()
            rows=[]
            for mode in ('base','stress'):
                for amount in SIZES:
                    try:
                        a,z=(b,r) if mode=='base' else stress(b,r)
                        rows.append((mode,amount,measure(a,z,amount),None))
                    except Refused as exc:
                        rows.append((mode,amount,None,str(exc)))
            cache[key]=rows
        for mode,amount,c,reason in cache[key]:
            if reason:
                refusals[f'{pair} {mode} {amount} {reason}']+=1
            else:
                for group in (liquidity,'all'):
                    tables[pair,mode,group,amount].append(c)
    costs={mode:{p:[[D(v),summary(tables[p,mode,'all',v])['p90']] for v in SIZES
                    if tables[p,mode,'all',v]] for p in PAIRS} for mode in ('base','stress')}
    sufficient=all(min(v)>=1368 for v in coverage.values())
    maximum_samples=30*1440
    missing=not sufficient or any((p,start+day*DAY) not in stops for p in PAIRS for day in range(30))
    reports={}
    for capital in (2000,1000):
        counts=Counter()
        tests=[]
        for pair in PAIRS:
            for day in range(30):
                for mode in costs:
                    row=dict(pair=pair,day=day,mode=mode)
                    try:
                        b,r=decisions[pair,day]
                        stop=stops[pair,start+day*DAY]
                        if mode=='stress':
                            b,r=stress(b,r)
                        plan=size(b,r,stop,D(capital),D(capital),costs[mode][pair])
                        ratio=plan['cost']/stop
                        row.update(plan,stop=stop,ratio=ratio,observed=measure(b,r,plan['qty']*plan['mid']),
                                   cap15=ratio<=D('.15'),cap35=ratio<=D('.35'))
                        counts[pair,mode]+=1
                    except KeyError:
                        row.update(reason='missing decision or warm-up')
                    except Refused as exc:
                        row.update(reason=str(exc))
                    tests.append(row)
        eligible=gate(counts)
        reports[str(capital)]=dict(pairs=eligible,tests=tests,
            passes={p:{m:counts[p,m] for m in costs} for p in PAIRS},
            verdict='inconclusive' if missing
            else 'pass' if len(eligible)>=2 else 'infeasible')
    return dict(start=start,coverage=coverage,scheduled_per_day=1440,scheduled_per_pair=maximum_samples,
                refusals=dict(refusals),costs=costs,books=reports,
                table={' '.join(map(str,k)):summary(v) for k,v in tables.items()})
