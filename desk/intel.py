"""Inert observations and pre-registered, isolated toy forecasts."""
from copy import deepcopy
from .fixtures import encode
from .market import midpoint
from .engine import DAY


def critic(claim):
    return ('Check broad market moves and thin depth. Reposts add no evidence. '
            'A transfer does not establish buying or causation.')


def observe(log, event, s):
    now = event['now']
    kind = event['kind']
    if kind == 'poll':
        log['polls'].append([now, event['success'], len(event['notices'])])
        if not event['success']:
            return
        for n in event['notices']:
            key = n['pair']+' '+n['claim']
            sources = log['claims'].setdefault(key, {})
            sources.setdefault(n['origin'],{}).setdefault(str(n['direction']),now)
    for pair,b in s['latest'].items():
        mid = midpoint(b)
        for item in log['queue']:
            if (kind=='book' and b.get('id')==event.get('id') and item['pair']==pair
                    and item['result'] is None and now>=item['expires']):
                item['result'] = ('unknown' if b['event'] != item['expires'] else
                                  'pass' if mid>item['base'] else 'failed')
        signature = [now//DAY, s['signals'].get(pair), b['asks'][0][0]-b['bids'][0][0],
                     sum(q for _,q in b['bids']), sum(q for _,q in b['asks']),
                     encode(log["claims"])]
        if signature == log['last'].get(pair) and kind!='research':
            continue
        log['last'][pair] = signature
        if now-b['event']+b['uncertainty']>10000:
            continue
        claims = {k:v for k,v in log['claims'].items() if k.startswith(pair+' ')}
        conflicts = [k for k,v in claims.items() if len({d for src in v.values() for d in src})>1]
        log['queue'].append(dict(pair=pair, registered=now, expires=now+DAY,
            sources=deepcopy(claims), conflicts=conflicts, base=mid, direction='up',
            benchmark='idle INR', falsifier='midpoint unchanged or lower after 24h',
            confidence='unknown: synthetic fixtures', critic=critic(claims), result=None))
