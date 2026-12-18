"""One isolated scenario. All time is supplied by the recorded input stream."""
from .market import D, ZERO, PAIRS, Refused, validate, check_book, midpoint, size, leg

DAY = 86400000


def initial(amount, reserve=False):
    return dict(start=D(amount), cash=D(amount), equity=D(amount), opening=D(amount),
                peak=D(amount), fees=ZERO, tax=ZERO, withheld=ZERO, reserve=reserve,
                now=None, manual=False, epoch=0, daily=False, retired=False, gaps=[],
                intent=None, position=None, exit=None, trades=[], rules={}, status={},
                latest={}, keys={}, signals={}, seen=[], skipped=[])


def cancel(s, reason):
    if s['intent']:
        s['skipped'].append([s['intent']['decision'], reason])
        s['intent'] = None


def queue(s, reason):
    if s['position']:
        if not s['exit']:
            s['exit'] = dict(at=s['now'], causes=[])
        if reason not in s['exit']['causes']:
            s['exit']['causes'].append(reason)


def gap(s, reason):
    if s['position']:
        queue(s, reason)
        s['equity'] = None
        if reason not in s['gaps']:
            s['gaps'].append(reason)


def mark(s, value):
    s['equity'] = value
    s['peak'] = max(s['peak'], value)
    if s['opening'] is not None and value <= s['opening']*D('.99'):
        s['daily'] = True
    if value <= s['peak']*D('.95'):
        s['retired'] = True
        queue(s, 'peak retirement')


def health(s, pair):
    rules = s['rules'].get(pair, {})
    validate(rules, s['now'])
    status = s['status'].get(pair)
    if not status or not status['active'] or not 0 <= s['now']-status['received'] <= 1800000:
        raise Refused('status unknown or suspended')
    return rules


def gate(s, pair):
    if pair not in PAIRS or s['manual'] or s['daily'] or s['retired'] or s['opening'] is None:
        raise Refused('entries halted')
    if s['position']:
        raise Refused('occupied')
    return health(s, pair)


def propose(s, e):
    decision, pair = e['decision'], e['pair']
    if decision in s['seen']:
        return 'duplicate decision'
    s['seen'].append(decision)
    try:
        rules = gate(s, pair)
        if s['intent']:
            raise Refused('pending')
        signal = s['signals'].get(pair)
        if not signal or signal['end'] != s['now'] or not signal['regime']:
            raise Refused('no complete warm-up')
        b = s['latest'].get(pair)
        if not b:
            raise Refused('missing book')
        check_book(b, s['now'], None, rules)
        plan = size(b, rules, signal['stop'], s['cash'], s['equity'], e['costs'])
        s['intent'] = dict(at=s['now'], decision=decision, pair=pair, epoch=s['epoch'],
                           stop=signal['stop'], costs=e['costs'], limit=plan['qty'],
                           regime=signal['regime'], spread=b['asks'][0][0]-b['bids'][0][0])
        return 'pending'
    except Refused as exc:
        s['skipped'].append([decision, str(exc)])
        return 'refused: '+str(exc)


def monitor(s, b, rules):
    p = s['position']
    sale, fee = leg(b['bids'], p['qty'], rules)
    p['valid_until'] = b['event']+10000-b['uncertainty']
    mark(s, s['cash']+s['withheld']+sale-fee)
    if sale <= p['qty']*p['trigger']:
        queue(s, 'stop')
    x = s['exit']
    if not x or b['event']-b['uncertainty'] < x['at']+2000:
        return 'exit queued' if x else 'marked'
    gross = (midpoint(b)-p['mid'])*p['qty']
    net = sale-fee-p['buy']-p['fee']
    tax = max(ZERO, sale-p['buy'])*D('.30')
    reserve = sale*D('.01') if s['reserve'] else ZERO
    s['cash'] += sale-fee-reserve
    s['withheld'] += reserve
    s['fees'] += fee
    s['tax'] += tax
    s['trades'].append(dict(**p, sale=sale, exit_fee=fee, tax=tax, net=net,
                            gross=gross, friction=gross-net, gross_r=gross/p['risk'],
                            net_r=net/p['risk'], causes=x['causes'], closed=s['now']))
    s['position'] = s['exit'] = None
    mark(s, s['cash']+s['withheld'])
    return 'sold'


def update(s, b):
    pair = b['pair']
    try:
        rules = health(s, pair)
        s['keys'][pair] = check_book(b, s['now'], s['keys'].get(pair), rules)
        s['latest'][pair] = b
        if s['position'] and s['position']['pair'] == pair:
            return monitor(s, b, rules)
    except Refused as exc:
        s['latest'].pop(pair, None)
        if s['position'] and s['position']['pair'] == pair:
            gap(s, str(exc))
        return 'invalid: '+str(exc)
    i = s['intent']
    if not i or i['pair'] != pair:
        return 'snapshot'
    if b['event']-b['uncertainty'] < i['at']+2000:
        return 'too early'
    try:
        gate(s, pair)
        if i['epoch'] != s['epoch']:
            raise Refused('halt epoch')
        plan = size(b, rules, i['stop'], s['cash'], s['equity'], i['costs'], i['limit'])
    except Refused as exc:
        cancel(s, str(exc))
        return 'cancelled: '+str(exc)
    s['cash'] -= plan['buy']+plan['fee']
    s['fees'] += plan['fee']
    s['position'] = dict(**plan, pair=pair, decision=i['decision'], opened=s['now'])
    s['intent'] = None
    monitor(s, b, rules)
    return 'bought'


def apply(s, e):
    kind, now, prev = e['kind'], e['now'], s['now']
    if prev is not None and now < prev:
        raise ValueError('nonmonotonic input')
    s['now'] = now
    p = s['position']
    if prev is not None and now//DAY != prev//DAY:
        s['opening'] = None if p else s['equity']
        if not p:
            s['daily'] = False
        elif now % DAY or now > p['valid_until']:
            gap(s, 'unknown midnight')
    if p and now > p['valid_until']:
        gap(s, 'mark expired')
    if s['intent'] and now-s['intent']['at'] >= 30000:
        cancel(s, 'timeout')
    if kind in ('pause','restart','outage'):
        cancel(s, kind)
        s['epoch'] += 1
        if kind == 'pause':
            s['manual'] = True
        else:
            s['latest'].clear()
            gap(s, kind)
        return kind
    if kind == 'resume':
        if s['retired'] or s['opening'] is None or s['equity'] is None or s['exit']:
            raise Refused('unhealthy')
        if not s['latest']:
            raise Refused('no healthy feed')
        for pair,b in s['latest'].items():
            check_book(b, now, None, health(s, pair))
        s['manual'] = False
        return 'resumed'
    if kind in ('rules','status'):
        pair = e['pair']
        if e['received'] > now:
            raise Refused('future metadata')
        s[kind][pair] = e
        if p and pair == p['pair']:
            try:
                rules = health(s, pair)
                leg(s['latest'][pair]['bids'], p['qty'], rules)
            except (Refused, KeyError):
                gap(s, 'untradable')
        return kind
    if kind == 'bars':
        s['signals'][e['pair']] = e['signal']
        return 'bars'
    if kind == 'entry':
        return propose(s, e)
    if kind == 'book':
        result = update(s, e)
        if p and now % DAY == 0 and s['opening'] is None and s['equity'] is not None and e['pair']==p['pair'] and e['event']==now:
            s['opening'] = s['equity']
            s['daily'] = False
        return result
    if kind in ('scheduled','horizon'):
        queue(s, kind)
        if kind == 'horizon':
            cancel(s, kind)
            s['manual'] = True
        return kind
    if kind == 'poll':
        return 'news only'
    if kind == 'tick':
        if p:
            try:
                health(s, p['pair'])
            except Refused as exc:
                gap(s, str(exc))
        return 'watchdog'
    raise Refused('unknown event')
