"""SQLite projection of synthetic market archives. No trading or network transport."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import time

from campaign.capture import normalize, parse
from campaign.feasibility import measure, validate_status
from desk.engine import DAY
from desk.fixtures import decode, encode, digest
from desk.market import PAIRS, D, check_book, validate, Refused, midpoint, aggregate

MINUTE=60000
HOUR=60*MINUTE
SCHEMA="""
CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY, policy TEXT, beat INTEGER);
CREATE TABLE IF NOT EXISTS attempts (
 id INTEGER PRIMARY KEY, received INTEGER, kind TEXT, pair TEXT, quality TEXT, reason TEXT, body TEXT);
CREATE INDEX IF NOT EXISTS source_times ON attempts(kind,pair,received,id);
CREATE TABLE IF NOT EXISTS rules(pair TEXT PRIMARY KEY, body TEXT);
CREATE TABLE IF NOT EXISTS quotes (
 id INTEGER PRIMARY KEY, pair TEXT, received INTEGER, slot INTEGER, baseline INTEGER, body TEXT);
CREATE INDEX IF NOT EXISTS book_time ON quotes(pair,received);
CREATE INDEX IF NOT EXISTS slot_count ON quotes(pair,baseline,slot);
CREATE TABLE IF NOT EXISTS candles (
 pair TEXT, event INTEGER, received INTEGER, backfill INTEGER, id INTEGER, body TEXT,
 PRIMARY KEY(pair,event,id)) WITHOUT ROWID;
"""


class Store:
    def __init__(self,path,policy):
        self.policy=policy
        self.db=sqlite3.connect(path)
        try:
            self.db.execute('PRAGMA trusted_schema=OFF')
            self.db.execute('PRAGMA journal_mode=WAL')
            self.db.execute('PRAGMA synchronous=FULL')
            self.db.executescript(SCHEMA)
            with self.db:
                key=digest(encode(policy))
                self.db.execute('INSERT OR IGNORE INTO config VALUES(1,?,NULL)',(key,))
                if self.db.execute('SELECT policy FROM config').fetchone()!=(key,):
                    raise ValueError('policy changed')
        except Exception:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def close(self):
        self.db.close()

    def heartbeat(self,now_ms):
        with self.db:
            self.db.execute('UPDATE config SET beat=?',(now_ms,))

    def digest(self):
        sha=hashlib.sha256()
        for table in ('config','attempts','rules','quotes','candles'):
            order='pair,event,id' if table=='candles' else '1'
            for row in self.db.execute(f'SELECT * FROM {table} ORDER BY {order}'):
                sha.update(encode([table,row]).encode())
        return sha.hexdigest()

    def ingest(self,row):
        with self.db:
            self._ingest(row)

    def _ingest(self,row):
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')
        p,kind,at,i=row['pair'],row['kind'],row['received'],row['attempt']
        if row.get('source')!='synthetic' or type(at)!=int or type(i)!=int:
            raise ValueError('only timestamped synthetic rows accepted')
        body=encode(row)
        last=self.db.execute('SELECT id,received FROM attempts ORDER BY id DESC LIMIT 1').fetchone()
        if i!=(last[0] if last else 0)+1:
            if self.db.execute('SELECT body FROM attempts WHERE id=?',(i,)).fetchone()==(body,):
                return
            raise ValueError('attempt gap or conflict')
        if last and at<last[1]:
            raise ValueError('out of order receipt')
        quality=row.get('quality','VALID').lower()
        if quality not in ('valid','degraded','invalid'):
            raise ValueError('unknown quality')
        reason=str(row.get('reason') or row.get('error_type') or '')
        if 'sha256' in row and row['sha256']!=digest(row['raw']):
            raise ValueError('payload drift')
        if not row.get('success') and quality=='valid':
            quality='invalid'
        if quality=='valid' and kind in ('book','metadata','hour','historical_candle'):
            self.db.execute('SAVEPOINT project')
            try:
                self._project(row,p,kind,at,i)
            except (ValueError,KeyError,ArithmeticError,TypeError,StopIteration,AttributeError) as exc:
                self.db.execute('ROLLBACK TO project')
                quality='invalid'
                reason=str(exc) or 'unusable record'
            self.db.execute('RELEASE project')
        self.db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?,?)',
                        (i,at,kind,p,quality,reason or quality,body))
        self.db.execute('UPDATE config SET beat=?',(at,))

    def _project(self,row,p,kind,at,i):
        data=parse(row['raw'])
        if kind=='metadata':
            for pair in PAIRS:
                r=normalize(kind,pair,data,at,self.policy,i,row)
                self.db.execute('INSERT OR REPLACE INTO rules VALUES(?,?)',(pair,encode(r)))
            return
        if p not in PAIRS:
            raise ValueError('unknown pair')
        if kind!='book':
            hours=normalize('hour',p,data,at,self.policy,i,row)
            for bar in hours:
                if (bar['event']%HOUR or bar['low']<=0 or bar['volume']<0 or
                    not all(bar['low']<=bar[f]<=bar['high'] for f in ('open','close'))):
                    raise ValueError('bad OHLC')
                self.db.execute('INSERT INTO candles VALUES(?,?,?,?,?,?)',
                    (p,bar['event'],at,int(kind=='historical_candle'),i,encode(bar)))
            return
        saved=self.db.execute('SELECT body FROM rules WHERE pair=?',(p,)).fetchone()
        if saved is None:
            raise ValueError('no metadata')
        r=decode(saved[0])
        if set(data)-{'timestamp','bids','asks','vs'}:
            raise ValueError('unknown fields')
        validate(r,at)
        validate_status(r,p,at)
        b=normalize(kind,p,data,at,self.policy,i,row)
        last=self.db.execute('SELECT body FROM quotes WHERE pair=? ORDER BY received DESC,id DESC LIMIT 1',(p,)).fetchone()
        key=decode(last[0])['key'] if last else None
        b['key']=check_book(b,at,key,r)
        if any(q%r['lot'] for side in ('bids','asks') for _,q in b[side]):
            raise ValueError('off lot')
        b.update(mid=midpoint(b),spread=b['asks'][0][0]-b['bids'][0][0],costs={})
        for n in (50,75,100,150,200,400,800):
            try:
                b['costs'][str(n)]=measure(b,r,n)
            except Refused:
                b['costs'][str(n)]=None
        slot=row.get('slot',at)
        baseline=(row.get('stream')=='baseline' and slot%MINUTE==0 and at<=slot
                  and slot-b['event']+b['uncertainty']<=10000)
        self.db.execute('INSERT INTO quotes VALUES(?,?,?,?,?,?)',(i,p,at,slot,baseline,encode(b)))


def _market(db,p,now):
    sample=db.execute('SELECT received,quality,reason FROM attempts WHERE kind="book" AND pair=? AND received<=? ORDER BY received DESC,id DESC LIMIT 1',(p,now)).fetchone()
    last=db.execute('SELECT body FROM quotes WHERE pair=? AND received<=? ORDER BY received DESC,id DESC LIMIT 1',(p,now)).fetchone()
    meta=db.execute('SELECT received,quality,body FROM attempts WHERE kind="metadata" AND received<=? ORDER BY received DESC,id DESC LIMIT 1',(now,)).fetchone()
    q=decode(last[0]) if last else {}
    age=now-q['received'] if last else None
    quality,reason=sample[1:] if sample else ('invalid','no attempts')
    if not meta or meta[1]!='valid' or now-meta[0]>1800000:
        quality,reason='invalid','missing or stale metadata'
    else:
        row=decode(meta[2])
        current=next(r for r in parse(row['raw']) if r['symbol']==p.replace('/',''))
        if current['status']!='active':
            quality,reason='invalid','market suspended'
    state=('offline' if age is None or age>300000 else 'stale' if age>90000
           else 'invalid' if quality!='valid' else 'fresh')
    result=dict(state=state,quality=quality,reason=reason,age_ms=age,received=q.get('received'),
                event=q.get('event'),uncertainty=q.get('uncertainty'),last_attempt=sample[0] if sample else None)
    if state in ('stale','fresh'):
        result.update(mid=q['mid'],spread=q['spread'])
    if state=='fresh':
        result.update(bids=q['bids'][:5],asks=q['asks'][:5],costs=q['costs'])
    today=now//DAY*DAY
    counts=dict(db.execute("""SELECT slot/? AS d,count(DISTINCT slot) FROM quotes
        WHERE pair=? AND baseline=1 AND slot BETWEEN ? AND ? AND received<=? GROUP BY d""",
        (DAY,p,today-29*DAY,now,now)))
    result['coverage']=[counts.get(day,0) for day in range(today//DAY-29,today//DAY+1)]
    result['today_due']=(now-today)//MINUTE+1
    result['missing_today']=result['today_due']-result['coverage'][-1]
    minute=now//MINUTE
    history={}
    for at,body in db.execute('SELECT received,body FROM quotes WHERE pair=? AND received BETWEEN ? AND ? ORDER BY received,id',(p,(minute-59)*MINUTE,now)):
        b=decode(body)
        history[at//MINUTE]=[b['mid'],b['spread']]
    result['history']=[[m,*history.get(m,[None,None])] for m in range(minute-59,minute+1)]
    bars={}
    for backfill,body in db.execute("""SELECT backfill,body FROM candles
        WHERE pair=? AND received<=? AND event>? ORDER BY backfill DESC,received,id""",(p,now,today-30*DAY)):
        bar=decode(body)
        bars[bar['event']]=bar|dict(backfill=bool(backfill))
    hours=sorted(bars.values(),key=lambda b:b['event'])
    result['hourly']=hours[-48:]
    result['last_status']=meta[0] if meta else None
    result['last_hour']=hours[-1]['event'] if hours else None
    result['daily']=aggregate(hours,24,now)
    for d in result['daily']:
        d['backfill']=any(bars[d['event']-j*HOUR]['backfill'] for j in range(24))
    return result


def snapshot(path,now_ms):
    path=Path(path)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=1)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        beat=db.execute('SELECT beat FROM config').fetchone()[0]
        markets={p:_market(db,p,now_ms) for p in PAIRS}
        count=db.execute('SELECT max(id) FROM attempts WHERE received<=?',(now_ms,)).fetchone()[0] or 0
        if beat is not None and beat>now_ms:
            beat=db.execute('SELECT received FROM attempts WHERE id=?',(count,)).fetchone() if count else None
            beat=beat[0] if beat else None
    state=max((m['state'] for m in markets.values()),key=('fresh','stale','invalid','offline').index)
    try:
        from operations.health import status
        operations=status(path.parent,now_ms)
    except (ImportError,OSError,ValueError,sqlite3.Error):
        operations=dict(state='unknown')
    data=dict(source='synthetic',eligible=False,as_of_utc=now_ms,state=state,markets=markets,
              operations=operations,heartbeat_ms=beat,attempts=count)
    return json.loads(json.dumps(data,default=float,allow_nan=False))


def demo_policy():
    return dict(clock_source_verified='fixture',book_event_time_verified='fixture',uncertainty_ms=250,
                tariff={p:dict(effective=0,tick='1',tier='fixture',currency='INR',fee='0.0059',
                               fee_step='0.00000001') for p in PAIRS})


def tick(store,now_ms,before_commit=None):
    """One synthetic update. No exchange connection. Identical rows replay identically."""
    now=now_ms
    rows=[]
    i=store.db.execute('SELECT coalesce(max(id),0) FROM attempts').fetchone()[0]
    def add(kind,pair,data):
        nonlocal i
        i+=1
        rows.append(dict(attempt=i,pair=pair,source='synthetic',success=True,quality='VALID',
                 kind=kind,raw=encode(data),received=now,sent=now-80,checked=now+5,
                 sent_mono=1000,received_mono=1080,checked_mono=1085,
                 tracking=f'C0000201,192.0.2.1,3,{now//1000-1},0.004,0,0,0,0,0,0.006,0.002,1,Normal',
                 stream='baseline',slot=now if now%MINUTE==0 else (now//MINUTE+1)*MINUTE))
        store._ingest(rows[-1])
    with store.db:
        add('metadata','*',[dict(pair='I-'+p.replace('/','_'),symbol=p.replace('/',''),step='0.00000001',
                    target_currency_precision=8,min_notional='10',min_quantity='0.00000001',status='active') for p in PAIRS])
        for p,base,qty in zip(PAIRS,(7600000,260000,12400),('0.00004','0.0012','0.025')):
            def price(t):
                offset=int(digest(p+str(t//MINUTE))[:6],16)%131-65
                return base+base*offset//10000
            last=store.db.execute('SELECT max(event) FROM candles WHERE pair=?',(p,)).fetchone()[0]
            if not last or last<now//HOUR*HOUR:
                bars=[]
                for t in range(last or (now//HOUR-96)*HOUR,now//HOUR*HOUR,HOUR):
                    a,b=price(t),price(t+HOUR)
                    bars.append(dict(time=t,open=a,close=b,low=min(a,b)-2,high=max(a,b)+2,volume=1))
                add('hour',p,bars)
            center=price(now)
            step=max(1,base//10000)*(1+now//MINUTE%3)
            add('book',p,dict(timestamp=now-100,bids={str(center-j*step):qty for j in range(1,6)},
                              asks={str(center+j*step):qty for j in range(1,6)}))

        if before_commit:
            before_commit(rows)


def seed(path,now_ms):
    with Store(path,demo_policy()) as store:
        tick(store,now_ms)


def rebuild(root,path,expected=None):
    """Materialize a sealed synthetic archive at an unused destination."""
    from campaign.offline_market import read,synthetic_policy,verify
    path=Path(path)
    policy=synthetic_policy(verify(root,expected)["start"])
    path.touch(exist_ok=False)
    with Store(path,policy) as store,store.db:
        for row in read(root,expected):
            store._ingest(row)
        result=store.digest()
    with Store(path,policy) as reopened:
        if reopened.digest()!=result:
            raise ValueError('persisted table digest mismatch')
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--expected')
    parser.add_argument('--now',type=int,help='UTC milliseconds for a fixture tick')
    args=parser.parse_args()
    if args.archive:
        print(rebuild(args.archive,args.path,args.expected))
    else:
        seed(args.path,args.now if args.now is not None else time.time_ns()//1000000)


if __name__=='__main__':
    main()
