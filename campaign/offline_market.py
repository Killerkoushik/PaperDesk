"""Deterministic offline market recorder. No network transport or credentials."""
import argparse
from collections import Counter, deque
from contextlib import ExitStack
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from decimal import Decimal as D
from email.utils import parsedate_to_datetime
import gzip
import hashlib
import heapq
import itertools
import json
import os
from pathlib import Path
import random

from desk.engine import DAY
from desk.market import PAIRS, check_book, midpoint, validate, Refused, aggregate
from desk.fixtures import encode, digest, immutable
from .capture import normalize, parse
from .clock import uncertainty
from .feasibility import measure, validate_status

START=1793491200000
MINUTE=60_000
HOUR=60*MINUTE
ZERO='0'*64
BASE=dict(zip(PAIRS,(7600000,260000,12400)))


def synthetic_policy(start=START):
    tariff=dict(tick='1',effective=start-DAY,tier='fixture',currency='INR',
                fee='0.0059',fee_step='0.00000001')
    # Never satisfy capture.authorize. The tariff and clock are simulations.
    return dict(clock_source_verified='fixture',book_event_time_verified='fixture',
                uncertainty_ms=250,tariff={p:tariff.copy() for p in PAIRS})


POLICY=synthetic_policy()


def date(ms):
    return datetime.fromtimestamp(ms//1000,timezone.utc).date().isoformat()


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


class Store:
    """UTC day segments with one global hash chain in receipt order."""
    def __init__(self,root):
        self.root=root
        self.days={}
        self.day=None
        self.files={}
        self.count=0
        self.head=ZERO
        self.stack=ExitStack()

    def close_day(self):
        self.stack.close()
        if self.day:
            entries={}
            for path in self.files:
                path.chmod(0o400)
                entries[str(path.relative_to(self.root))]=sha(path)
            text=encode(dict(head=self.head,count=self.count,files=entries))
            immutable(self.root/self.day/'manifest.json',text)
            self.days[self.day]=digest(text)
            self.files.clear()

    def append(self,row):
        day=date(row['received'])
        if self.day!=day:
            self.close_day()
            self.day=day
        pair=row['pair'].replace('/','_').replace('*','all')
        path=self.root/day/'fixture'/row['kind']/(pair+'.jsonl.gz')
        if path not in self.files:
            path.parent.mkdir(exist_ok=True,parents=True)
            raw=self.stack.enter_context(path.open('xb'))
            self.stack.callback(os.fsync,raw.fileno())
            self.stack.callback(raw.flush)
            self.files[path]=self.stack.enter_context(gzip.GzipFile(
                fileobj=raw,filename='',mode='wb',mtime=0,compresslevel=3))
        self.count+=1
        row.update(attempt=self.count,previous=self.head)
        text=encode(row)
        self.head=digest(text)
        self.files[path].write(text.encode()+b'\n')


def _rows(root,manifest):
    head=ZERO
    count=0
    previous=-1
    seen={'manifest.json'}
    for day,expected in sorted(manifest['days'].items()):
        if datetime.strptime(day,'%Y-%m-%d').date().isoformat()!=day:
            raise ValueError('invalid day')
        file=root/day/'manifest.json'
        seen.add(str(file.relative_to(root)))
        if sha(file)!=expected:
            raise ValueError(f'changed manifest {file}')
        info=json.loads(file.read_bytes())
        with ExitStack() as files:
            streams=[]
            for name,checksum in info['files'].items():
                p=root/name
                parts=Path(name).parts
                if (len(parts)!=4 or parts[:2]!=(day,'fixture') or
                        any(x in ('','..','.') for x in name.split('/')) or
                        not name.endswith('.jsonl.gz') or
                        not p.resolve().is_relative_to((root/day).resolve()) or sha(p)!=checksum):
                    raise ValueError(f'changed segment {p}')
                seen.add(name)
                streams.append(map(json.loads,files.enter_context(gzip.open(p,'rb'))))
            for row in heapq.merge(*streams,key=lambda r:r['attempt']):
                count+=1
                if (row['previous']!=head or row['attempt']!=count or row['received']<previous or
                        row['source']!='synthetic' or date(row['received'])!=day or
                        digest(row['raw'])!=row['sha256']):
                    raise ValueError(f'broken chain at {count}')
                previous=row['received']
                head=digest(encode(row))
                yield row
        if info['head']!=head or info['count']!=count:
            raise ValueError(f'bad day seal {day}')
    if count!=manifest['attempts'] or head!=manifest['head'] or count==0:
        raise ValueError('incomplete archive')
    if {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}!=seen:
        raise ValueError('archive contains unsealed files')


def verify(root,expected=None):
    root=Path(root)
    if any(p.is_symlink() for p in root.rglob('*')):
        raise ValueError('archive links forbidden')
    raw=(root/'manifest.json').read_bytes()
    if expected is not None and hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('independent root mismatch')
    manifest=json.loads(raw)
    for _ in _rows(root,manifest):
        pass
    return manifest


def read(root,expected=None):
    root=Path(root)
    yield from _rows(root,verify(root,expected))


@dataclass(frozen=True)
class Job:
    kind:str
    pair:str
    slot:int
    stream:str
    deadline:int
    retry:int=0
    hours:int=0


def retry_after(value,now):
    try:
        if str(value).isdigit():
            return int(value)*1000
        return max(0,int(parsedate_to_datetime(value).timestamp()*1000)-now)
    except (ValueError,TypeError,OverflowError):
        return 0


class Gate:
    """Single rolling budget, endpoint breakers and half-open probes."""
    def __init__(self,limit):
        if type(limit)!=int or limit<1:
            raise ValueError('invalid budget')
        self.limit=limit
        self.calls=deque()
        self.blocked=0
        self.until={}
        self.errors=Counter()

    def ready(self,kind,now):
        while self.calls and self.calls[0]<=now-MINUTE:
            self.calls.popleft()
        return max(now,self.blocked,self.until.get(kind,0),
                   self.calls[0]+MINUTE if len(self.calls)>=self.limit else 0)

    def result(self,kind,now,status,delay):
        if status==429:
            self.blocked=max(self.blocked,now+delay)
        if status in (408,429,0) or status>=500:
            self.errors[kind]+=1
            self.until[kind]=now+max(delay,30000 if self.errors[kind]>=3 else 0)
        else:
            self.errors[kind]=0
            self.until.pop(kind,None)


def tracking(now):
    return f'C0000201,192.0.2.1,3,{now//1000-1},0.004,0,0,0,0,0,0.006,0.002,1,Normal'


def fixture(job,now):
    """Injected transport result is status, response text, latency ms, Retry-After."""
    p=job.pair
    if job.kind=='metadata':
        body=[dict(pair='I-'+q.replace('/','_'),symbol=q.replace('/',''),step='0.00000001',
                   target_currency_precision=8,min_notional='10',min_quantity='0.00000001',
                   status='active') for q in PAIRS]
    elif job.kind=='clock':
        body=dict(tracking=tracking(now))
    else:
        price=BASE[p]
        if job.kind=='book':
            center=price+((now//1000)%19-9)*max(1,price//20000)
            step=max(1,price//10000)
            qty=('0.00004','0.0012','0.025')[PAIRS.index(p)]
            body=dict(timestamp=now-50,
                      bids={str(center-step*i):qty for i in range(1,6)},
                      asks={str(center+step*i):qty for i in range(1,6)})
        elif job.kind=='ticker':
            body=dict(last_price=price)
        else:
            body=[]
            for h in range(job.hours):
                t=job.slot-(job.hours-h)*HOUR
                center=price+(t//HOUR%13-6)*max(1,price//1000)
                body.append(dict(time=t,open=center-1,low=center-2,high=center+2,close=center,volume=10))
    return 200,encode(body),75,None


class Quality:
    def __init__(self,policy):
        self.policy=policy
        self.rules={}
        self.latest={}
        self.prior={}
        self.repeat=Counter()
        self.mid={}
        self.candles={}
        self.locked=False

    def assess(self,row,job,idx):
        now=row['received']
        kind,p=job.kind,job.pair
        try:
            row['uncertainty_ms']=uncertainty(row,self.policy)
        except ValueError as exc:
            return 'DEGRADED',str(exc)
        if now>job.deadline:
            return 'INVALID','late arrival'
        data=parse(row['raw'])
        if kind=='metadata':
            rules={q:normalize(kind,q,data,now,self.policy,idx,row) for q in PAIRS}
            version=digest(encode(data))
            row['rules_hash']=version
            if self.rules and self.version!=version:
                self.locked=True
            self.version=version
            self.rules=rules
            if self.locked:
                return 'DEGRADED','rule review required'
        elif kind=='book':
            if self.locked:
                return 'INVALID','rule review required'
            r=self.rules[p]
            b=normalize(kind,p,data,now,self.policy,idx,row)
            at=job.slot if job.stream=='baseline' else now
            validate(r,at)
            validate_status(r,p,at)
            key=check_book(b,at,self.latest.get(p),r)
            if any(q%r['lot'] for side in ('bids','asks') for _,q in b[side]):
                return 'INVALID','off lot'
            row['event']=b['event']
            if set(data)-{'timestamp','bids','asks','vs'}:
                return 'DEGRADED','unknown book fields'
            ladder=digest(encode([b['bids'],b['asks']]))
            self.repeat[p]=self.repeat[p]+1 if self.prior.get(p)==ladder else 1
            self.prior[p]=ladder
            if self.repeat[p]>10:
                return 'DEGRADED','static feed'
            self.latest[p]=key
            self.mid[p]=midpoint(b)
            try:
                measure(b,r,800)
                row['fillable_800']=True
            except Refused:
                row['fillable_800']=False
        elif kind=='ticker':
            if p in self.mid and abs(D(data['last_price'])/self.mid[p]-1)>D('.02'):
                return 'DEGRADED','ticker divergence'
        elif kind in ('hour','historical_candle'):
            hours=normalize('hour',p,data,now,self.policy,idx,row)
            events={h['event'] for h in hours}
            if len(hours)!=job.hours or events!={job.slot-i*HOUR for i in range(job.hours)}:
                return 'INVALID','unpublished or incomplete candles'
            revisions=[]
            for h in hours:
                if not (0<h['low']<=min(h['open'],h['close'])<=max(h['open'],h['close'])<=h['high']
                        and h['volume']>=0):
                    return 'INVALID','bad OHLCV'
            for h in hours:
                key=(kind,p,h['event'])
                values=tuple(h[k] for k in ('open','high','low','close','volume'))
                if key in self.candles and self.candles[key]!=values:
                    revisions.append(h['event'])
                self.candles[key]=values
            row['revisions']=revisions
            if kind=='hour':
                row['lag_ms']=now-job.slot
                close=self.candles[kind,p,job.slot][3]
                if p in self.mid and abs(close/self.mid[p]-1)>D('.02'):
                    return 'DEGRADED','candle divergence'
        return 'VALID','valid'


def jobs(start,minutes,history_days,exposed):
    # Backfill only after midnight so all requested calendar days have closed.
    end=start+minutes*MINUTE
    for n in range(0,history_days*24,500):
        close=start-n*HOUR
        for p in PAIRS:
            yield start+2000+n//500*3000,Job('historical_candle',p,close,'historical',start+600000,hours=min(500,history_days*24-n))
    for m in range(minutes):
        t=start+m*MINUTE
        if m%15==0:
            yield t-40000,Job('metadata','*',t,'metadata',t-9000)
        yield t-35000,Job('clock','*',t,'diagnostic',t)
        for p in PAIRS:
            yield t-8000,Job('book',p,t,'baseline',t)
            if m%5==0:
                yield t-2000,Job('ticker',p,t,'diagnostic',t+10000)
            if t%HOUR==0:
                yield t+1000,Job('hour',p,t,'observed',t+300000,hours=6)
    for t in range(start-30000,end,5000):
        burst=t%DAY>=DAY-30000 or t%DAY<=150000
        for p in PAIRS:
            if burst or (p==exposed and t>=start):
                yield t,Job('book',p,t,'burst' if burst else 'exposed',t+4999)


def run(root,minutes=6,*,start=START,history_days=0,faults=False,transport=fixture,
        clock=tracking,limit=120,exposed=None):
    """Simulate UTC scheduling without sleeping. Publish the root manifest last."""
    if start%DAY or minutes<1 or not 0<=history_days<=952 or exposed not in (*PAIRS,None):
        raise ValueError('invalid UTC midnight, duration, backfill or held pair')
    root=Path(root)
    root.mkdir(exist_ok=False,parents=True)
    store=Store(root)
    policy=synthetic_policy(start)
    check=Quality(policy)
    gate=Gate(limit)
    rng=random.Random(33)
    pending=[]
    seq=itertools.count()
    def enqueue(due,j):
        heapq.heappush(pending,(due,next(seq),j))
    for due,j in jobs(start,minutes,history_days,exposed):
        enqueue(due+rng.randrange(51),j)
    now=pending[0][0]
    counts=Counter()
    coverage={p:[0]*((minutes+1439)//1440) for p in PAIRS}
    historical=Counter()
    try:
        while pending:
            due,_,j=heapq.heappop(pending)
            now=max(now,due)
            k,p=j.kind,j.pair
            ready=now if k=='clock' else gate.ready(k,now)
            if now<ready<=j.deadline:
                enqueue(ready,j)
                continue
            row=dict(kind=k,pair=p,source='synthetic',slot=j.slot,stream=j.stream,
                     retry=j.retry,deadline=j.deadline,sent=now,sent_mono=now-start+DAY)
            probe=gate.errors[k]>=3
            retry=None
            if ready>=j.deadline:
                reason='open circuit' if probe else 'budget or deadline'
                row.update(dispatched=False,quality='INVALID',reason=reason,status=None,raw='')
            else:
                if k!='clock':
                    gate.calls.append(now)
                n=(j.slot-start)//MINUTE
                try:
                    status,raw,elapsed,header=transport(j,now)
                    if faults and k=='book':
                        if j.stream=='baseline' and n==0 and p==PAIRS[0] and not j.retry:
                            status,raw,header=429,'','1'
                        if j.stream=='baseline' and n==1 and p==PAIRS[0]:
                            raw=encode(dict(timestamp=now-50,bids={'101':'1'},asks={'99':'1'}))
                        if n==3:
                            status,raw=503,''
                    if elapsed>5000:
                        status,raw,elapsed,header=408,'',5000,None
                except OSError as exc:
                    status,raw,elapsed,header=0,'',100,None
                    row['error_type']=type(exc).__name__
                now+=elapsed
                try:
                    report=clock(now)
                except (OSError,ValueError):
                    report=None
                if report and faults and k=='clock' and n==2:
                    report=report.replace('0.004','2.000')
                row.update(dispatched=True,raw=raw,status=status,tracking=report,
                           received=now,received_mono=row['sent_mono']+elapsed,
                           checked=now,checked_mono=row['sent_mono']+elapsed,probe=probe)
                transient=status in (0,408,429) or status>=500
                delay=max(retry_after(header,now),min(30000,500*2**min(j.retry,6))+rng.randrange(101))
                gate.result(k,now,status,delay)
                if k=='clock':
                    raw=encode(dict(tracking=report))
                    row.update(raw=raw)
                if status==200:
                    try:
                        quality,reason=check.assess(row,j,store.count+1)
                    except (ValueError,TypeError,KeyError,ArithmeticError,StopIteration,AttributeError) as exc:
                        quality,reason='INVALID',str(exc) or 'missing record'
                    if reason=='unpublished or incomplete candles' and k=='hour':
                        retry=now+5000
                else:
                    quality,reason='INVALID',row.get('error_type',f'HTTP {status}')
                    if transient:
                        row.update(retry_after=header,blocked_until=gate.until[k])
                        if j.retry<2:
                            retry=gate.until[k]
                row.update(quality=quality,reason=reason)
            ok=row['quality']=='VALID'
            if k=='metadata' and not ok:
                check.rules.clear()
            row.update(sha256=digest(row['raw']),received=now,latency_ms=now-row['sent'],success=ok)
            if retry is not None and retry<j.deadline:
                enqueue(retry,replace(j,retry=j.retry+1))
                row['retry_at']=retry
            if ok and j.stream=='baseline':
                coverage[p][(j.slot-start)//DAY]+=1
            if ok and j.stream=='historical':
                historical[p]+=j.hours
            counts[row['reason']]+=1
            store.append(row)
        store.close_day()
    finally:
        store.stack.close()
    result=dict(source='synthetic',eligible=False,start=start,minutes=minutes,
                attempts=store.count,head=store.head,days=store.days,counts=dict(counts),
                coverage=coverage,missed={p:minutes-sum(v) for p,v in coverage.items()},
                historical_hours={p:historical[p] for p in PAIRS},requested_history_days=history_days,
                rules_blocked=check.locked)
    immutable(root/'manifest.json',encode(result))
    return verify(root)


def daily(root,*,historical=False,cutoff=None,expected=None):
    """Closed UTC days only. The latest revision received by cutoff wins."""
    manifest=verify(root,expected)
    kind='historical_candle' if historical else 'hour'
    hours={p:[] for p in PAIRS}
    policy=synthetic_policy(manifest['start'])
    latest=0
    for row in _rows(Path(root),manifest):
        now=row['received']
        if cutoff is not None and now>cutoff:
            continue
        latest=now
        if row['success'] and row['kind']==kind:
            hours[row['pair']].extend(normalize('hour',row['pair'],parse(row['raw']),
                                              now,policy,row['attempt'],row))
    return {p:aggregate(values,24,latest) for p,values in hours.items()}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--minutes',type=int,default=6)
    parser.add_argument('--history-days',type=int,default=0)
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--faults',action='store_true')
    parser.add_argument('--expected')
    args=parser.parse_args()
    result=(verify(args.folder,args.expected) if args.verify else
            run(args.folder,args.minutes,history_days=args.history_days,faults=args.faults))
    print(encode(result))
    print('Manifest SHA256',sha(args.folder/'manifest.json'))
