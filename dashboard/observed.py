"""Offline rehearsal only. No transport, credentials, or paper ledger writes."""
import argparse
from contextlib import closing
from decimal import Decimal as D
import gzip
import hashlib
import json
from random import Random
from pathlib import Path
import sqlite3
import tempfile

from campaign.capture import normalize
from campaign.feasibility import measure, validate_status
from desk.engine import DAY
from desk.fixtures import digest, encode, rules
from desk.market import PAIRS, Refused, check_book, validate, midpoint

START=1793491200000  # November 1, 2026 UTC
MINUTE=60000
SLOTS=30*1440
SCENES={'Healthy':0,'Stale':2,'Outage':6,'Crossed book':7,'Clock drift':8,
        'Late quote':9,'Shallow depth':10,'Recovered':11}
POLICY=dict(uncertainty_ms=250,clock_source_verified='fixture',book_event_time_verified='fixture')


def generate(path):
    """Write deterministic simulated public books, including failed attempts."""
    with path.open('xb') as target, gzip.GzipFile(fileobj=target,filename='',mode='wb',mtime=0,compresslevel=2) as out:
        rng=Random(304)
        drift=[0,0,0]
        for slot in range(SLOTS+12):
            stage=slot-SLOTS
            for k,p in enumerate(PAIRS):
                # Market-specific gaps include a day at 95% and a day just below.
                missing=(slot//1440==6+k*6 and slot%1440<72+k) or 1<=stage<=6
                if missing:
                    row=[slot,p,None,None,None,None,'timeout']
                else:
                    base=(7600000,260000,12400)[k]
                    drift[k]+=rng.randint(-12,12)-int(drift[k]/180)
                    center=base+base*drift[k]//10000
                    step=(760,26,1)[k]*rng.choice((1,1,1,2,2,3))
                    qty=('0.00004','0.0012','0.025')[k] if stage!=10 else '0.00000001'
                    bids={str(center-i*step):qty for i in range(1,6)}
                    asks={str(center+i*step):qty for i in range(1,6)}
                    if stage==7:
                        asks[str(center-2*step)]=qty
                    row=[slot,p,bids,asks,12000 if stage==9 else 3100,400 if stage==8 else 4,None]
                out.write((encode(row)+'\n').encode())
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assess(row,previous):
    slot,p,bids,asks,lag,offset,error=row
    now=START+slot*MINUTE
    if error:
        return error,None,None
    received=now-3000
    raw=dict(timestamp=now-lag,bids=bids,asks=asks)
    timing=dict(sent=received-80,received=received,checked=received+5,
                sent_mono=1000,received_mono=1080,checked_mono=1085,
                tracking=f'C0000201,192.0.2.1,3,{received//1000-1},{D(offset)/1000},0,0,0,0,0,0.006,0.002,1,Normal')
    # Fixed illustrative tariff. Simulate the 15-minute metadata heartbeat.
    stamp=now-slot%15*MINUTE-5000
    r=rules(pair=p,received=stamp,effective=START-DAY,lot=D('.00000001'),
            min_qty=D('.00000001'),precision=8,minimum=D(10),tick=D('1'))
    try:
        b=normalize('book',p,raw,received,POLICY,slot,timing)
        validate(r,now)
        validate_status(r,p,now)
        key=check_book(b,now,previous.get(p),r)
        if any(q%r['lot'] for side in ('asks','bids') for _,q in b[side]):
            raise Refused('off lot')
        previous[p]=key
        return 'valid',b,r
    except (ValueError,Refused) as exc:
        return str(exc),None,None


def ingest(db,raw,expected):
    db.executescript("""
        CREATE TABLE samples(slot INTEGER, pair TEXT, reason TEXT, mid INTEGER,
          spread INTEGER, PRIMARY KEY(slot,pair)) WITHOUT ROWID;
        CREATE TABLE frames(slot INTEGER, pair TEXT, body TEXT, PRIMARY KEY(slot,pair));
    """)
    last={}
    previous={}
    chain=hashlib.sha256()
    with raw.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=expected:
            raise ValueError('fixture checksum mismatch')
        f.seek(0)
        with gzip.GzipFile(fileobj=f) as stream:
            total=0
            for line in stream:
                row=json.loads(line)
                slot,p=row[:2]
                if (slot,p)!=(total//3,PAIRS[total%3]):
                    raise ValueError('missing, duplicate or misplaced slot')
                total+=1
                reason,b,r=assess(row,previous)
                mid=spread=None
                if b:
                    mid=int(midpoint(b))
                    spread=int(b['asks'][0][0]-b['bids'][0][0])
                    last[p]=b,r
                sample=(slot,p,reason,mid,spread)
                db.execute('INSERT INTO samples VALUES(?,?,?,?,?)',sample)
                chain.update(encode(sample).encode())
                if slot>=SLOTS:
                    data=frame(slot,reason,*last[p])
                    body=json.dumps(data,sort_keys=True,default=float,allow_nan=False)
                    db.execute('INSERT INTO frames VALUES(?,?,?)',(slot,p,body))
                    chain.update(body.encode())
            if total!=(SLOTS+12)*3:
                raise ValueError('incomplete fixture')
    return chain.hexdigest()


def frame(slot,reason,b,r):
    now=START+slot*MINUTE
    age=now-b['received']
    state='offline' if age>300000 else 'stale' if age>90000 else 'fresh'
    if reason!='valid' and reason!='timeout':
        state='invalid'
    data=dict(state=state,quality='valid' if reason=='valid' else 'invalid',reason=reason,
              received=b['received'],age_ms=age,event=b['event'],uncertainty=b['uncertainty'])
    if state in ('fresh','stale'):
        data.update(mid=midpoint(b),spread=b['asks'][0][0]-b['bids'][0][0])
    if reason=='valid':
        data.update(bids=b['bids'],asks=b['asks'],costs={})
        for amount in (200,400,800):
            try:
                data['costs'][amount]=measure(b,r,amount)
            except Refused:
                data['costs'][amount]=None
    return data


def table_digest(db):
    """Recompute the logical digest from committed rows in replay order."""
    chain=hashlib.sha256()
    for slot,p,reason,mid,spread,body in db.execute("""
            SELECT s.slot,s.pair,s.reason,s.mid,s.spread,f.body
            FROM samples s LEFT JOIN frames f USING(slot,pair) ORDER BY s.slot,s.pair"""):
        chain.update(encode((slot,p,reason,mid,spread)).encode())
        if body is not None:
            chain.update(body.encode())
    if db.execute('SELECT count(*) FROM frames').fetchone()[0]!=36:
        raise ValueError('missing or extra frame')
    return chain.hexdigest()


def report(db,raw_hash,table_hash):
    if table_digest(db)!=table_hash:
        raise ValueError('stored rows differ from ingest')
    coverage={}
    for p in PAIRS:
        coverage[p]=[v for v, in db.execute("""SELECT sum(reason='valid') FROM samples
            WHERE pair=? AND slot<? GROUP BY slot/1440 ORDER BY slot/1440""",(p,SLOTS))]
    scenes={}
    for name,index in SCENES.items():
        slot=SLOTS+index
        markets={}
        for p,body in db.execute('SELECT pair,body FROM frames WHERE slot=?',(slot,)):
            data=json.loads(body)
            data['history']=[list(row) for row in db.execute("""SELECT slot,mid,spread,reason FROM samples
                WHERE pair=? AND slot BETWEEN ? AND ? ORDER BY slot""",(p,slot-59,slot))]
            markets[p]=data
        scenes[name]=dict(as_of=START+slot*MINUTE,markets=markets)
    return dict(source='synthetic',mode='fixture',eligible=False,start=START,
                raw_hash=raw_hash,table_hash=table_hash,coverage=coverage,scenes=scenes)


def build(folder,raw,expected):
    folder.mkdir(parents=True,exist_ok=False)
    target=folder/'observed.db'
    with closing(sqlite3.connect(target)) as db, db:
        db.execute('PRAGMA journal_mode=WAL')
        table_hash=ingest(db,raw,expected)
    with closing(sqlite3.connect(target.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        data=report(db,expected,table_hash)
    text=encode(data)
    (folder/'fixtures.json').write_text(text)
    print('Tables',table_hash,'Report',digest(text))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--replay',type=Path)
    args=parser.parse_args()
    if args.replay:
        raw=args.replay/'raw.jsonl.gz'
        expected=(args.replay/'raw.sha256').read_text().strip()
        build(args.folder,raw,expected)
        if (args.folder/'fixtures.json').read_bytes()!=(args.replay/'fixtures.json').read_bytes():
            raise SystemExit('report drift')
    else:
        with tempfile.TemporaryDirectory() as tmp:
            raw=Path(tmp)/'raw.jsonl.gz'
            expected=generate(raw)
            build(args.folder,raw,expected)
            (args.folder/raw.name).write_bytes(raw.read_bytes())
            (args.folder/'raw.sha256').write_text(expected+'\n')
