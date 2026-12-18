"""Statistical tests for fixed-capital daily P&L. No exchange access."""
from decimal import Decimal as D
from statistics import mean, pstdev
from math import comb, sqrt, isfinite
from random import Random

DELTA = D('.0001')
HORIZONS = (365,548,730)
BLOCKS = (14,7,28)
DRAWS = 10000


def annual(cycles, days):
    return 365*cycles/days if days else None


def adjusted(hits, draws=99999, exact=False):
    return min(D(1), D(200)*(hits+int(not exact))/(draws+int(not exact)))


def schedules(strata):
    n = 1
    for slots, count in strata:
        n *= comb(slots,count)
    return n


def circular(x, length):
    n = len(x)
    total = sum(x[i%n] for i in range(length))
    out = []
    for i in range(n):
        out.append(total)
        total += x[(i+length)%n]-x[i]
    return out


def lower(x, fixed, block=14, seed=33):
    """fixed is the once-only cost divided by starting capital."""
    n = len(x)
    if n < block or len(set(x))<2 or not all(map(isfinite,x)):
        return None
    k,r = divmod(n,block)
    # Integer sums avoid cancellation at zero or on constant block totals.
    values = [D(str(v)) for v in x]
    scale = 10**max(0,-min(v.as_tuple().exponent for v in values))
    units = [int(v*scale) for v in values]
    full, tail = circular(units,block),circular(units,r)
    rng = Random(seed).randrange
    totals = [sum(full[rng(n)] for _ in range(k)) + (tail[rng(n)] if r else 0)
              for _ in range(DRAWS)]
    if min(totals)==max(totals):
        return None
    return (D(sorted(totals)[499])/scale-D(str(fixed)))/n


def classify(rate,pnl,after,cycles,bounds,missing=(),breaches=()):
    gaps = list(missing)
    if cycles < 30:
        gaps.append('fewer than 30 cycles')
    if len(bounds)!=3 or None in bounds:
        gaps.append('degenerate or incomplete bootstrap')
    elif len({v>0 for v in bounds})>1:
        gaps.append('block sensitivity reversal')
    support = bool(bounds and bounds[0] is not None and bounds[0]>0)
    failures = [label for label,ok in [('below daily hurdle',rate>=DELTA),
                ('nonpositive standalone P&L',pnl>0),('nonpositive after charge',after>0)] if not ok]
    level = ('R0' if breaches else 'R1' if gaps else 'R0' if failures else
             'R2' if not support else 'R3')
    return dict(level=level, statistical=support, economic=not failures,
                lower_above_delta=bool(support and bounds[0]>DELTA),
                reasons=list(breaches)+gaps+failures+([] if support else ['no statistical support']))


def drawdown(values):
    high, worst = values[0], D(0)
    for v in values:
        high = max(high,v)
        worst = max(worst,1-v/high)
    return worst


def assess(equity, costs, setup, trades, missing=(), breaches=(), seed=33):
    a = equity[0]
    n = len(equity)-1
    if not n or len(costs)!=n or min(*costs,setup)<0:
        raise ValueError('expense series mismatch')
    recurring = [(b-v-c)/a for v,b,c in zip(equity,equity[1:],costs)]
    pnl = equity[-1]-a-sum(costs)-setup
    tax = sum(max(D(0),t['sale']-t['buy'])*D('.30') for t in trades)
    if sum(t['net'] for t in trades)!=equity[-1]-a:
        missing = [*missing,'unreconciled trading P&L']
    if drawdown(equity)>=D('.05'):
        breaches = [*breaches,'peak breach']
    standalone = [a]
    for i in range(n):
        standalone.append(equity[i+1]-sum(costs[:i+1])-setup)
    bounds = [lower(recurring,setup/a,k,seed+k) for k in BLOCKS]
    rate = pnl/(a*n)
    result = classify(rate,pnl,pnl-tax,len(trades),bounds,missing,breaches)
    return dict(**result, bounds=bounds, daily=rate, rupees=pnl, excess=pnl-DELTA*a*n,
                after_charge=pnl-tax, trading_return=equity[-1]/a-1,
                trading_drawdown=drawdown(equity), standalone_drawdown=drawdown(standalone),
                cycles=len(trades), setup=setup, recurring=sum(costs))


def floor(references, minimum=365):
    return next((h for h in HORIZONS if h>=minimum and any(
        row['horizon']==h and row['passed'] for series in references for row in series)),None)


def binomial_upper(hits,n):
    if hits==n:
        return 1.
    from math import lgamma, log, exp, log1p
    lo,hi=0.,1.
    factors=[lgamma(n+1)-lgamma(i+1)-lgamma(n-i+1) for i in range(hits+1)]
    for _ in range(60):
        p=(lo+hi)/2
        if p>=1:
            break
        cdf=sum(exp(f+i*log(p)+(n-i)*log1p(-p)) for i,f in enumerate(factors))
        if cdf>.05:
            lo=p
        else:
            hi=p
    return hi
