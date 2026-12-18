"""Standalone read-only CoinDCX collector. Only the three literal public GET routes."""
import json
import time
import re
from http.client import HTTPSConnection
from pathlib import Path
from desk.market import D,PAIRS,validate,aggregate
from desk.fixtures import digest,encode
from .archive import Journal,checked
from desk.engine import DAY
from .clock import stamp,tracking,uncertainty

HOST='api.coindcx.com'
ROUTES={'metadata':'/exchange/v1/markets_details','book':'/market_data/orderbook',
        'hour':'/market_data/candles'}


def authorize(policy,now):
    for key in ('rights','local_retention','capture_verified','fees_verified','rules_verified',
                'clock_source_verified','book_event_time_verified'):
        if not isinstance(policy.get(key),str) or not policy[key].strip():
            raise PermissionError('missing evidence: '+key)
    if not (policy['valid_from']<=now<policy['expires'] and
            type(policy.get('uncertainty_ms')) is int and 0<=policy['uncertainty_ms']<=250 and policy['max_requests_minute']>=7):
        raise PermissionError('invalid permission, clock or rate limit')


def fetch(kind,pair,policy):
    authorize(policy,time.time_ns()//1000000)
    path=ROUTES[kind]
    if kind!='metadata':
        if not re.fullmatch('[A-Z]-((BTC)|(ETH)|(SOL))_INR',pair):
            raise ValueError('unsupported symbol')
        path+='?pair='+pair
        if kind=='hour':
            path+='&interval=1h&limit=500'
    conn=HTTPSConnection(HOST,timeout=4)
    try:
        conn.request('GET',path)
        response=conn.getresponse()
        if response.status!=200:
            raise OSError('HTTP '+str(response.status))
        raw=response.read(8000001)
        if len(raw)>8000000:
            raise ValueError('oversize')
        return 'https://'+HOST+path,raw.decode()
    finally:
        conn.close()


def parse(raw):
    return json.loads(raw,parse_float=D)


def normalize(kind,pair,data,at,policy,idx,row=None):
    if row is not None:
        if row.get('received')!=at:
            raise ValueError('clock receipt mismatch')
        bound=uncertainty(row,policy)
    else:
        # Fixture-only parsing without clock evidence. check_book rejects it.
        bound=251
    if kind=='metadata':
        row=next(r for r in data if r['symbol']==pair.replace('/',''))
        if row['pair'].split('-')[-1]!=pair.replace('/','_'):
            raise ValueError('symbol mismatch')
        cfg=policy['tariff'][pair]
        r=dict(kind='rules',pair=pair,received=at,now=at,effective=cfg['effective'],
               lot=D(row['step']),precision=int(row['target_currency_precision']),
               tick=D(cfg['tick']),minimum=D(row['min_notional']),min_qty=D(row['min_quantity']),
               active=row['status']=='active',tier=cfg['tier'],currency=cfg['currency'],
               fee=D(cfg['fee']),fee_step=D(cfg['fee_step']),symbol=row['pair'])
        if r['active']:
            validate(r,at)
        return r
    if kind=='book':
        event=data.get('timestamp') if isinstance(data,dict) else None
        if type(event) is not int or event<=0:
            raise ValueError('missing or invalid venue timestamp')
        if row is not None:
            proof=policy.get('book_event_time_verified')
            if not isinstance(proof,str) or not proof.strip():
                raise ValueError('unverified venue timestamp semantics')
            if event>at or at-event+bound>10000:
                raise ValueError('future or stale venue timestamp')
        levels={k:sorted([(D(p),D(q)) for p,q in data[k].items()],reverse=k=='bids')
                for k in ('bids','asks')}
        return dict(kind='book',pair=pair,received=at,now=at,event=event,
                    uncertainty=bound,id=idx,sequence=int(data.get('vs',0)),
                    full=True,**levels)
    if kind!='hour':
        raise ValueError('unsupported feed')
    return [dict(event=int(v['time'])+3600000,revision=at,received=at,
                **{k:D(v[k]) for k in ('open','high','low','close','volume')})
            for v in data if int(v['time'])+3600000<=at]


def request_record(kind,pair,code,policy):
    row=dict(success=False)
    row['sent'],row['sent_mono']=stamp()
    try:
        try:
            source,raw=fetch(kind,code,policy)
        finally:
            row['received'],row['received_mono']=stamp()
        row.update(source=source,raw=raw,sha256=digest(raw))
        row['tracking']=tracking()
        row['checked'],row['checked_mono']=stamp()
        row['uncertainty_ms']=uncertainty(row,policy)
        data=parse(raw)
        at=row['received']
        if kind=='metadata':
            row['metadata']={p:normalize(kind,p,data,at,policy,at,row) for p in PAIRS}
        else:
            normalize(kind,pair,data,at,policy,at,row)
        row['success']=True
    except (OSError,ValueError,KeyError,StopIteration,ArithmeticError,TypeError,AttributeError) as exc:
        row.update(error=str(exc),error_type=type(exc).__name__)
    return row


def next_book(now,interval,lead):
    """UTC grid, with one request lead milliseconds before each minute."""
    if (type(interval) is not int or interval<1000 or 60000%interval or
            type(lead) is not int or not 0<lead<10000):
        raise ValueError('invalid sampling interval or deadline margin')
    return ((now+lead)//interval+1)*interval-lead


def capture(folder,policy,once=False):
    authorize(policy,time.time_ns()//1000000)
    folder.mkdir(mode=0o700,exist_ok=True)
    with Journal(folder) as journal:
        _collect(journal,policy,once)


def _collect(journal,policy,once):
    metadata={}
    cadence=policy.get('book_interval_ms',60000)
    lead=policy['book_lead_ms']
    first=next_book(time.time_ns()//1000000,cadence,lead)
    due={('book',p):first for p in PAIRS}
    calls=[]
    while True:
        for kind in ROUTES:
            for pair in (['*'] if kind=='metadata' else PAIRS):
                now=time.time_ns()//1000000
                authorize(policy,now)
                if (not once and now<due.get((kind,pair),0)) or (kind!='metadata' and pair not in metadata):
                    continue
                calls=[t for t in calls if t>now-60000]
                if len(calls)>=policy['max_requests_minute']:
                    continue
                calls.append(now)
                code=None if pair=='*' else metadata[pair]['symbol']
                attempt=journal.begin(due.get((kind,pair),now) if not once else now,kind,pair)
                record=request_record(kind,pair,code,policy)
                at=record['received']
                if kind=='metadata':
                    metadata=record.pop('metadata',{})
                record.update(pair=pair,kind=kind,policy=digest(encode(policy)))
                journal.finish(attempt,record)
                if kind=='book':
                    due[kind,pair]=next_book(max(now,at),cadence,lead)
                if kind=='metadata':
                    # Status is mandatory even if complete rules remain unchanged.
                    due[kind,pair]=now+900000
                if kind=='hour':
                    due[kind,pair]=(now//3600000+1)*3600000+2000
        if once:
            return
        time.sleep(.2)


def records(folder,policy,anchor=None):
    if not anchor:
        raise ValueError('operator archive commitment required')
    for rec in checked(folder,anchor):
        if rec['policy']!=digest(encode(policy)):
            raise ValueError('policy drift')
        if not rec['success']:
            continue
        if digest(rec['raw'])!=rec['sha256']:
            raise ValueError('payload drift')
        for pair in PAIRS if rec['pair']=='*' else [rec['pair']]:
            yield pair,normalize(rec['kind'],pair,parse(rec['raw']),rec['received'],policy,rec['received'],rec)


def measured(folder,policy,start,anchor=None):
    rules={}
    status={}
    pending={}
    for p,e in records(folder,policy,anchor):
        if isinstance(e,list):
            continue
        received=e['received']
        # Include status changes through the cutoff, never after it.
        if p in pending and pending[p][0]['now']<received:
            yield pending.pop(p)
        if e['kind'] in ('rules','status'):
            if e['kind']=='rules':
                rules[p]=e
            status[p]=dict(pair=p,active=e['active'],received=received)
            if p in pending:
                b,_=pending[p]
                pending[p]=b,rules[p]|dict(status=status[p])
        elif e['kind']=='book' and p in rules:
            at=((received+59999)//60000)*60000
            if start<=at<start+30*DAY:
                pending[p]=e|dict(now=at),rules[p]|dict(status=status[p])
    yield from pending.values()


def daily_history(folder,policy,anchor=None):
    """Selection only. Preserve the first captured closed version of each hour."""
    hours={p:{} for p in PAIRS}
    for p,e in records(folder,policy,anchor):
        if isinstance(e,list):
            for hour in e:
                hours[p].setdefault(hour['event'],hour)
    return {p:aggregate(list(h.values()),24,time.time_ns()//1000000) for p,h in hours.items()}
