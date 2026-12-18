"""Local observation consumer. The capture process has no ledger access."""
from collections import defaultdict
from pathlib import Path
import time
import os
from desk.fixtures import digest,decode,encode
from desk.market import PAIRS,aggregate
from desk.engine import DAY
from .capture import normalize,parse,authorize
from .forward import Run
from .intelligence import Registry,refresh
from desk.market import midpoint


def consume(path,policy,now,hours):
    raw=path.read_text()
    if not path.stem.endswith('-'+digest(raw)):
        raise ValueError('bad capture')
    row=decode(raw)
    at=row['received']
    if at>now or row['policy']!=digest(encode(policy)):
        raise ValueError('bad timestamp or policy')
    if not row['success']:
        return [dict(kind='outage')] if row['kind']=='book' else []
    if digest(row['raw'])!=row['sha256']:
        raise ValueError('corrupted capture')
    inputs=[]
    for p in PAIRS if row['pair']=='*' else [row['pair']]:
        e=normalize(row['kind'],p,parse(row['raw']),at,policy,at,row)
        if isinstance(e,list):
            for h in e:
                old=hours[p].get(h['event'])
                if old is None or h['received']>=old['received']:
                    hours[p][h['event']]=h
            for bar in aggregate(list(hours[p].values()),24,at):
                inputs.append(dict(kind='candle',pair=p,bar=bar,received=at))
        else:
            inputs.append(e)
            if e['kind']=='rules':
                inputs.append(dict(kind='status',pair=p,active=e['active'],received=at))
    return inputs


def watch(root,inbox,policy):
    """Poll a short-lived capture inbox. Archive files remain with the collector."""
    from .validation import roles
    run=Run(root)
    if not run.cfg['synthetic']:
        roles('execution')
    log=Registry(root/'intelligence.sqlite')
    next_poll=0
    seen=set()
    hours=defaultdict(dict)
    previous=None
    try:
        while True:
            wall=time.time_ns()//1000000
            mono=time.monotonic_ns()//1000000
            if wall<run.cfg['start']-30*DAY and previous is None:
                time.sleep(.05)
                continue
            # Scheduled cutoffs consume only inputs already received by that instant.
            for deadline in (run.due,run.cfg['end']-32000,run.cfg['end'],run.decision_at or 0):
                if previous and previous[0]<deadline<=wall<=deadline+250:
                    wall=deadline
                    break
            batch=[]
            if previous is None and run.index:
                batch.append(dict(kind='restart'))
            if previous and (abs(wall-previous[0]-(mono-previous[1]))>250 or mono-previous[1]>2000):
                batch.append(dict(kind='outage'))
            previous=wall,mono
            try:
                authorize(policy,wall)
                hour=wall//3600000
                if previous and len(seen)>50000:
                    seen={v for v in seen if int(v.split('-')[0])>=(hour-1)*3600000}
                paths=[file for h in (hour-1,hour) for file in (inbox/str(h)).glob('*.json')]
                for path in sorted(paths):
                    if path.name in seen or int(path.name.split('-')[0])>wall:
                        continue
                    if int(path.name.split('-')[0])>=wall-1800000:
                        batch.extend(consume(path,policy,wall,hours))
                    seen.add(path.name)
            except (PermissionError,ValueError,KeyError,ArithmeticError,OSError):
                batch.append(dict(kind='outage'))
            if wall>=next_poll:
                next_poll=wall+60000
                try:
                    batch.append(refresh(log,inbox/'notices',policy.get('feeds',{}),wall))
                except (OSError,KeyError,ValueError):
                    batch.append(dict(kind='poll',success=False,unresolved=True))
            if (root/'PAUSE').exists() and not run.books['primary']['manual']:
                batch.append(dict(kind='pause'))
            batch.sort(key=lambda v:(v.get('event',0),v.get('sequence',0),v.get('id',0)))
            run.append(dict(now=max(wall,run.last),inputs=batch))
            primary=run.books['primary']
            books=primary['latest']
            if batch and all(p in books and wall-books[p]['event']<=10000 for p in PAIRS):
                market=sum(midpoint(books[p])/run.cfg['history'][p][-1]['close'] for p in PAIRS)/3
                for p in PAIRS:
                    b=books[p]
                    signal=primary['signals'].get(p)
                    if signal:
                        log.observe(p,wall,midpoint(b),market,signal['regime'],
                                    b['asks'][0][0]-b['bids'][0][0],sum(q for _,q in b['bids']))
            if run.reports is not None and not any(s['position'] for s in run.books.values()):
                return run.reports
            target=min(wall+1000,*(v for v in (run.due,run.cfg['end']-32000,run.cfg['end'],run.decision_at or 0)
                                     if v>wall),wall+1000)
            time.sleep(max(0,(target-time.time_ns()//1000000)/1000))
    finally:
        log.db.close()
        run.close()
