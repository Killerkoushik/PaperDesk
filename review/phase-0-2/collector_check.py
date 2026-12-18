"""Compare three virtual minute cutoffs through two paths. No external I/O."""
import gzip
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch

from campaign import capture
from campaign.archive import seal,verify
from campaign.feasibility import calculate
from dashboard.observed import START,MINUTE,PAIRS,POLICY
from desk.market import midpoint
from desk.fixtures import encode

ROOT=Path(__file__).parent/'fixture'
codes={'I-'+p.replace('/','_'):p for p in PAIRS}
metadata=[dict(pair=c,symbol=p.replace('/',''),step='0.00000001',target_currency_precision=8,
               min_notional='10',min_quantity='0.00000001',status='active') for c,p in codes.items()]
tariff=dict(tick='1',effective=START-86400000,tier='fixture',currency='INR',fee='0.0059',fee_step='0.00000001')
policy=POLICY|dict(rights='fixture',local_retention='fixture',capture_verified='fixture',
                   fees_verified='fixture',rules_verified='fixture',valid_from=START-MINUTE,
                   expires=START+4*MINUTE,max_requests_minute=60,book_lead_ms=8000,
                   book_interval_ms=MINUTE,tariff={p:tariff for p in PAIRS})
now=START-30000
with gzip.open(ROOT/'raw.jsonl.gz') as f:
    data=[json.loads(next(f)) for _ in range(9)]


class End(Exception):
    pass


def advance(seconds):
    global now
    now+=int(seconds*1000)
    if now>=START+2*MINUTE:
        raise End


def response(kind,code,policy):
    advance(.1)
    body=metadata if kind=='metadata' else []
    if kind=='book':
        slot=(now-START+MINUTE-1)//MINUTE
        row=data[slot*3+PAIRS.index(codes[code])]
        body=dict(timestamp=now-100,bids=row[2],asks=row[3])
    return 'fixture://local',encode(body)


with TemporaryDirectory() as tmp:
    root=Path(tmp)/'raw'
    target=Path(tmp)/'seal.json'
    with patch.object(capture,'fetch',response),patch.object(capture,'stamp',lambda:(now,now)), \
         patch.object(capture.time,'time_ns',lambda:now*1000000),patch.object(capture.time,'sleep',advance), \
         patch.object(capture,'tracking',lambda:f'C0000201,192.0.2.1,3,{now//1000-1},0.004,0,0,0,0,0,0.006,0.002,1,Normal'), \
         patch.object(capture,'HTTPSConnection',side_effect=AssertionError('network disabled')):
        try:
            capture.capture(root,policy)
        except End:
            pass
    anchor=seal(root,target)
    assert anchor==verify(root,target) and anchor['failed']==0
    samples=list(capture.measured(root,policy,START,anchor))
    result=calculate(samples,START,{})
    assert len(samples)==9 and all(result['coverage'][p][0]==3 for p in PAIRS)
    db=sqlite3.connect((ROOT/'observed.db').resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        for b,_ in samples:
            slot=(b['now']-START)//MINUTE
            row=db.execute('SELECT mid,spread,reason FROM samples WHERE slot=? AND pair=?',(slot,b['pair'])).fetchone()
            assert row==(midpoint(b),b['asks'][0][0]-b['bids'][0][0],'valid')
    finally:
        db.close()
    print('Matched all nine midpoint, spread and validity checks.',anchor)
