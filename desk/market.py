"""Pure decimal operations for the offline INR venue."""
from decimal import Decimal as D, ROUND_CEILING
from statistics import median, pstdev
from math import log

PAIRS = ('BTC/INR', 'ETH/INR', 'SOL/INR')
ZERO = D(0)


def aggregate(hours, width, now):
    """Use the latest revision actually received. Times denote UTC closes in ms."""
    assert width in (4, 24)
    step = 3600000
    groups = {}
    for h in sorted(hours, key=lambda r: (r['received'], r['revision'])):
        t = h['event']
        if t % step or not t <= h['revision'] <= h['received'] <= now:
            continue
        end = ((t - 1) // (width * step) + 1) * width * step
        groups.setdefault(end, {})[t] = h
    bars = []
    for end, group in sorted(groups.items()):
        if len(group) == width:
            rows = [group[t] for t in sorted(group)]
            bars.append(dict(event=end, open=rows[0]['open'], close=rows[-1]['close'],
                             high=max(r['high'] for r in rows), low=min(r['low'] for r in rows),
                             volume=sum(r['volume'] for r in rows)))
    return bars


def features(bars, end, width=24):
    rows = bars[-220:]
    if len(rows) < 220 or any(r['event'] != end-i*width*3600000
                              for i, r in enumerate(reversed(rows))):
        return None
    prices = [r['close'] for r in rows]
    if min(prices) <= 0:
        return None
    returns = [log(b/a) for a, b in zip(prices, prices[1:])]
    vols = [pstdev(returns[i-20:i]) for i in range(len(returns)-180, len(returns)+1)]
    trend = 'up' if prices[-1]*50 > sum(prices[-50:]) else 'down'
    vol = 'high' if vols[-1] > median(vols[:-1]) else 'low'
    tr = [max(r['high'], p)-min(r['low'], p)
          for r, p in zip(rows[-14:], prices[-15:-1])]
    return dict(regime=trend+'-'+vol, stop=sum(tr)/7/prices[-1], close=prices[-1])


class Refused(ValueError):
    pass


def validate(rules, now):
    for key in ('fee', 'lot', 'tick', 'minimum', 'min_qty', 'precision', 'fee_step',
                'effective', 'received', 'tier', 'currency', 'active'):
        if rules.get(key) is None:
            raise Refused('missing '+key)
    if not rules['active'] or not rules['tier']:
        raise Refused('suspended or tier unknown')
    if not (rules['effective'] <= now and 0 <= now-rules['received'] < 86400000):
        raise Refused('expired rules')
    if (rules['currency'] != 'INR' or not 0 <= rules['fee'] < 1 or
            min(rules[k] for k in ('lot','tick','min_qty','minimum','fee_step')) <= 0
            or rules['lot'] % D(1).scaleb(-rules['precision'])):
        raise Refused('unsupported rules')


def check_book(b, now, previous, rules):
    t, u = b['event'], b['uncertainty']
    if not 0 <= u <= 250 or not t <= b['received'] <= now or now-t+u > 10000:
        raise Refused('clock or stale book')
    if not b['full'] or not b['bids'] or not b['asks']:
        raise Refused('incomplete snapshot')
    key = [t, b['sequence'], b['id']]
    if previous and key <= previous:
        raise Refused('out of order')
    for side, sign in [('bids', -1), ('asks', 1)]:
        levels = b[side]
        if any(p <= 0 or q <= 0 or p % rules['tick'] for p,q in levels):
            raise Refused('bad level')
        if any((y[0]-x[0])*sign <= 0 for x,y in zip(levels, levels[1:])):
            raise Refused('unordered ladder')
    if b['bids'][0][0] >= b['asks'][0][0]:
        raise Refused('crossed')
    return key


def walk(levels, qty):
    value = ZERO
    for price, depth in levels:
        taken = min(qty, depth)
        value += price*taken
        qty -= taken
        if not qty:
            return value
    raise Refused('depth')


def charge(amount, rules):
    step = rules['fee_step']
    return (amount*rules['fee']/step).to_integral_value(rounding=ROUND_CEILING)*step


def leg(levels, qty, rules):
    if qty < rules['min_qty'] or qty % rules['lot']:
        raise Refused('lot or minimum quantity')
    value = walk(levels, qty)
    if value < rules['minimum']:
        raise Refused('minimum value')
    return value, charge(value, rules)


def midpoint(book):
    return (book['asks'][0][0]+book['bids'][0][0])/2


def size(book, rules, stop, cash, equity, costs, limit=None):
    """Find a feasible lot, bounded by the original intent. INR fees only."""
    if not 0 < stop < 1 or not costs:
        raise Refused('missing costs or invalid stop')
    mid, lot, tick = midpoint(book), rules['lot'], rules['tick']
    cap = min(cash, equity/5)
    budget = equity*D('.005')
    qty = min(cap/mid, budget/stop/mid, limit if limit is not None else cap/mid)
    qty = (qty//lot)*lot
    shifted = [((p*(1-stop)//tick)*tick, q) for p,q in book['bids']]
    while qty > 0:
        n = qty*mid
        if n < rules['minimum'] or qty < rules['min_qty']:
            raise Refused('minimum')
        try:
            buy, fee = leg(book['asks'], qty, rules)
            sale, out = leg(book['bids'], qty, rules)
        except Refused as exc:
            if str(exc) != 'depth':
                raise
            qty = min(sum(q for _,q in book[s]) for s in ('asks','bids'))//lot*lot
            continue
        band = next((v for k,v in sorted(costs) if k >= n), None)
        if band is None or band < 0:
            raise Refused('missing cost band')
        c = max(band, (buy+fee-sale+out)/n)
        risk = n*(stop+c)
        if c <= stop/4 and risk <= budget and buy+fee <= cap:
            try:
                leg(shifted, qty, rules)
            except Refused as exc:
                raise Refused('stop sale '+str(exc)) from exc
            return dict(qty=qty, buy=buy, fee=fee, mid=mid, cost=c, risk=risk,
                        breakeven=c/(stop+c), trigger=mid*(1-stop))
        target = min(qty-lot, budget/(stop+c)/mid, cap*qty/(buy+fee))
        if c > stop/4:
            # A lower band or shallower level may improve the estimate.
            if (book['asks'][0][0]-book['bids'][0][0])/mid+2*rules['fee'] > stop/4:
                raise Refused('cost filter')
            if band > stop/4:
                target = min(target, max((k for k,v in costs if k<n and v<=stop/4),
                                         default=ZERO)/mid)
        qty = target//lot*lot
    raise Refused('cost or size')
