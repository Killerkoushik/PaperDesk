"""Deterministic offline news laboratory. Never fetch a URL or modify a ledger."""
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
from statistics import median, pstdev
from urllib.parse import urlsplit
import argparse
import json
import re
import sqlite3
import unicodedata

from desk.fixtures import digest, encode, immutable, decode
from desk.market import PAIRS

M=60000
H=60*M
DAY=24*H
NOW=1796083200000
SOURCES={
    'Venue':(1,15,True),
    'Protocol':(1,60,False),
    'Regulator':(1,15,True),
    'Wire':(2,30,False),
    'Bulletin':(2,30,False)
}
REGISTRY={name:dict(tier=tier,minutes=minutes,required=required,parser='fixture-json-v1',
                  url='fixture://'+name.lower()+'/feed',terms='Generated local records only',
                  approved='2026-12-18',expires_minutes=30 if required else minutes*2)
          for name,(tier,minutes,required) in SOURCES.items()}
RULES={
    'Chain halt':('S3',r'(?:network|chain|blockchain) (?:halt|outage|down|stoppage|paused)'),
    'Suspension':('S3',r'(?:trading|deposits?|withdrawals?) (?:temporarily )?(?:halt|suspend|paus|disabl|stop|frozen)|suspension of (?:trading|withdrawals|deposits)'),
    'Delisting':('S3',r'delist|pair removal|remove trading pair'),
    'Security incident':('S3',r'\b(?:exploit|hack|security breach|security incident|compromis|private key theft)'),
    'Maintenance':('S2',r'maintenance|scheduled downtime'),
    'Regulatory action':('S2',r'tax rule|regulatory action|registration restriction'),
    'Upgrade':('S2',r'hard fork|protocol upgrade'),
    'Stablecoin stress':('S2',r'depeg|lost its peg'),
    'Macro release':('S1',r'policy rate|central bank|inflation report')
}
CONFIG=dict(version=1,sources=REGISTRY,rules=RULES)
CONFIG_HASH=digest(encode(CONFIG))


def classify(title):
    text=unicodedata.normalize('NFKC',title).casefold()
    if not re.search(r'\b(?:no|not|denies|denied|rumour|rumor|avoids|test|drill|false|simulated)\b',text):
        for kind,(level,pattern) in RULES.items():
            if re.search(pattern,text):
                return kind,level
    return 'Unclassified','Review'


def due(source,last,now,series=()):
    """Optional stress poll from complete trailing minute rows, all prices in INR."""
    cfg=REGISTRY[source]
    if last is None or now-last>=cfg['minutes']*M:
        return True
    if cfg['tier']!=1 or now-last<5*M or len(series)<43203:
        return False
    rows=series[-43203:]
    if not 0<=now-rows[-1]['received']<=M or any(b['received']-a['received']!=M for a,b in zip(rows,rows[1:])):
        return False
    baseline=rows[:-3]
    p90=sorted(x['spread'] for x in baseline)[38879]
    returns=[rows[i]['mid']/rows[i-60]['mid']-1 for i in range(-1-480*60,-1,60)]
    return (all(x['spread']>p90 for x in rows[-3:]) or
            abs(rows[-1]['mid']/rows[-61]['mid']-1)>4*pstdev(returns) or
            rows[-1]['depth']<median(x['depth'] for x in baseline)/2)


def normalize(n,source,t):
    if not isinstance(n,dict):
        raise ValueError('invalid notice')
    title=' '.join(n['title'].split())
    if not title or len(title)>240:
        raise ValueError('invalid title')
    kind,level=classify(title)
    url=urlsplit(n['url'])
    if (url.scheme!='fixture' or url.netloc!=source.lower() or
            not re.fullmatch(r'/[a-z0-9_-]{1,80}',url.path)):
        raise ValueError('unapproved link')
    lead=' '.join(n.get('lead','').split())[:180]
    fingerprint=digest(unicodedata.normalize('NFKC',title+' '+lead).casefold())
    key=n.get('event',fingerprint)
    if not isinstance(key,str) or not re.fullmatch('[a-z0-9_-]{1,80}',key):
        raise ValueError('invalid event id')
    pair=n['pair']
    origin=n.get('origin',source)
    action=n.get('action','report')
    if (pair not in (*PAIRS,'All') or origin not in REGISTRY or
            action not in ('report','resolve','dispute')):
        raise ValueError('invalid metadata')
    if kind=='Regulatory action':
        pair='All'
    start=n.get('start',t)
    end=n.get('end')
    if type(start)!=int or (end is not None and (type(end)!=int or end<=start)):
        raise ValueError('invalid window')
    if kind in ('Maintenance','Upgrade') and end is None:
        raise ValueError('missing window')
    if kind=='Maintenance':
        end+=30*M
    elif kind=='Regulatory action':
        end=t+DAY
        start=t
    elif level=='S3':
        end=None
        start=t
    return dict(id=key,title=title,lead=lead,kind=kind,severity=level,pair=pair,
                source=source,tier=REGISTRY[source]['tier'],origin=origin,seen=t,
                url=url._replace(query='',fragment='').geturl(),fingerprint=fingerprint,
                start=start,end=end,action=action)


class Desk:
    """One source registry, immutable raw receipts and a rebuildable event index."""
    def __init__(self,db):
        self.db=db
        db.executescript("""
          CREATE TABLE polls(id INTEGER PRIMARY KEY,source TEXT,t INTEGER,state TEXT,reason TEXT,hash TEXT);
          CREATE TABLE revisions(poll INTEGER,body TEXT);
          CREATE TABLE snapshots(t INTEGER PRIMARY KEY,body TEXT);
          CREATE TABLE studies(id INTEGER PRIMARY KEY,body TEXT);
        """)

    def ingest(self,receipt):
        src,t=receipt['source'],receipt['received']
        if src not in REGISTRY or type(t)!=int:
            raise ValueError('unregistered source or invalid time')
        prior=self.db.execute('SELECT max(t) FROM polls').fetchone()[0]
        if prior is not None and t<prior:
            raise ValueError('out of order receipt')
        body=receipt['body']
        old=self.db.execute("SELECT hash FROM polls WHERE source=? AND state!='FAILED' ORDER BY id DESC LIMIT 1",(src,)).fetchone()
        h=digest(body)
        reason=''
        notices=[]
        try:
            if receipt.get('redirect',REGISTRY[src]['url'])!=REGISTRY[src]['url']:
                raise ValueError('redirect refused')
            if len(body.encode())>2000000 or not 0<=receipt.get('elapsed_ms',0)<=10000:
                raise ValueError('size or timeout')
            status=receipt.get('status',200)
            if status==304 and old:
                h=old[0]
            elif status==200:
                batch=json.loads(body)
                if not isinstance(batch,list) or len(batch)>1000:
                    raise ValueError('bad payload')
                notices=[normalize(n,src,t) for n in batch]
            else:
                raise ValueError('HTTP failure')
            state='OK_NOCHANGE' if old and old[0]==h or not notices else 'OK_NEW'
        except (TypeError,ValueError,AttributeError,KeyError,RecursionError):
            state='FAILED'
            reason='Invalid response or source policy violation'
            notices=[]
        key=self.db.execute('INSERT INTO polls VALUES(NULL,?,?,?,?,?)',(src,t,state,reason,h)).lastrowid
        for n in notices:
            self.db.execute('INSERT INTO revisions VALUES(?,?)',(key,encode(n)))
        return state

    def snapshot(self,t):
        feeds=[]
        unknown=[]
        for s,cfg in REGISTRY.items():
            last=self.db.execute('SELECT state,t FROM polls WHERE source=? AND t<=? ORDER BY id DESC LIMIT 1',(s,t)).fetchone()
            ok=self.db.execute("SELECT max(t) FROM polls WHERE source=? AND state!='FAILED' AND t<=?",(s,t)).fetchone()[0]
            stale=ok is None or t-ok>cfg['expires_minutes']*M
            if stale and cfg['required']:
                unknown.append(s)
            feeds.append(dict(name=s,tier=cfg['tier'],required=cfg['required'],last_ok=ok,
                              stale=stale,state=last[0] if last else 'UNKNOWN'))
        groups=defaultdict(list)
        for body, in self.db.execute('SELECT body FROM revisions JOIN polls ON id=poll WHERE t<=? ORDER BY poll,revisions.rowid',(t,)):
            n=json.loads(body)
            groups[n['id'],n['pair'],n['kind']].append(n)
        events=[cluster(items,t) for items in groups.values()]
        events.sort(key=lambda e:e['first'],reverse=True)
        veto={}
        for p in PAIRS:
            blocks=[e for e in events if e['blocking'] and e['pair'] in ('All',p)]
            veto[p]=dict(state='BLOCK' if blocks else 'UNKNOWN' if unknown else 'CLEAR',
                         reasons=[e['kind'] for e in blocks] or unknown,
                         evidence=[dict(id=e['id'],url=e['url'],end=e['end']) for e in blocks])
        return dict(source='synthetic',as_of=t,feeds=feeds,events=events,veto=veto,config_hash=CONFIG_HASH)


def cluster(items,now):
    reports=[i for i in items if i['action']=='report']
    # Latest revision at the highest applicable source tier.
    primary=min(reports or items,key=lambda x:(x['tier'],-x['seen']))
    last=max((i['seen'] for i in reports),default=-1)
    resolved=any(i['action']=='resolve' and i['tier']==1 and i['seen']>last for i in items)
    conflict=any(i['action']=='dispute' for i in items)
    origins={i['origin'] for i in reports}
    official=any(i['tier']==1 for i in reports)
    confirmed=official or (len(origins)>=2 and primary['kind']!='Regulatory action')
    start,end=primary['start'],primary['end']
    if primary['kind']=='Regulatory action' and official:
        start=min(i['seen'] for i in reports if i['tier']==1)
        end=start+DAY
    status=('Resolved' if resolved else 'Conflicting' if conflict else
            'Unclassified' if primary['kind']=='Unclassified' else
            'Unconfirmed' if not confirmed else 'Expired' if end is not None and now>=end
            else 'Scheduled' if start>now else 'Active')
    active=confirmed and not resolved and start<=now and (end is None or now<end)
    blocking=active and primary['severity'] in ('S2','S3') and primary['kind']!='Stablecoin stress'
    return primary|dict(first=items[0]['seen'],last=items[-1]['seen'],status=status,confirmed=confirmed,
                        basis='Primary' if official else f'{len(origins)} origins',blocking=blocking,
                        evidence=[{k:i[k] for k in ('source','origin','url','seen','action')} for i in items])


def study(events,rows,now):
    """Keep only the first complete quote per hour known by the evaluation cutoff."""
    quotes=defaultdict(dict)
    for r in sorted(rows,key=lambda q:q['received']):
        t=r['received']
        if not 0<=t<=now or not all(isfinite(r[k]) and r[k]>0 for k in ('mid','spread','depth')):
            continue
        quotes[r['pair']].setdefault(t//H*H,[t,r['mid'],r['spread'],r['depth']])
    output=[]
    for event in events:
        if not event['confirmed'] or event['first']>now or event['kind']=='Unclassified':
            continue
        for p in PAIRS if event['pair']=='All' else [event['pair']]:
            anchor=((event['first']+H-1)//H)*H
            def path(t):
                return [quotes[p].get(t+i*H) for i in range(-24,25)]
            samples=path(anchor)
            status='Pending' if anchor+25*H>now else 'Incomplete' if None in samples else 'Complete'
            result=dict(id=event['id'],kind=event['kind'],pair=p,anchor=anchor,status=status,
                        samples=samples,missing=samples.count(None),controls=[],excluded=0)
            output.append(result)
            if status!='Complete':
                continue
            def weekend(t):
                return datetime.fromtimestamp(t//1000,timezone.utc).weekday()>=5
            def change(a):
                return 100*(a[-1][1]/a[24][1]-1)
            result['return_pct']=change(samples)
            blocked=[((e['first']+H-1)//H)*H for e in events if e['pair'] in ('All',p) and e['first']<=now]
            for t in sorted(quotes[p],reverse=True):
                if t>=anchor or (anchor-t)%DAY or weekend(t)!=weekend(anchor):
                    continue
                if any(abs(t-b)<=48*H for b in blocked):
                    continue
                match=path(t)
                if None in match:
                    result['excluded']+=1
                    continue
                result['controls'].append([t,change(match)])
                if len(result['controls'])==20:
                    break
            if len(result['controls'])==20:
                result['median_pct']=median(v for _,v in result['controls'])
            else:
                result['status']='Insufficient controls'
    return output


def fixtures():
    def poll(s,t,items=(),**kw):
        return dict(source=s,received=t,body=encode(items),**kw)
    def item(s,key,title,pair,**kw):
        return dict(event=key,title=title,pair=pair,url=f'fixture://{s.lower()}/{key}',**kw)
    for name in SOURCES:
        yield poll(name,NOW-5*DAY)
    yield poll('Venue',NOW-4*DAY,[item('Venue','window','Scheduled downtime for matching engine',PAIRS[0],end=NOW-4*DAY+H)])
    yield poll('Protocol',NOW-3*DAY,[item('Protocol','upgrade','Protocol upgrade scheduled',PAIRS[1],end=NOW-3*DAY+2*H)])
    for i in range(24*4,0,-1):
        for name in ('Venue','Regulator'):
            yield poll(name,NOW-i*15*M,[],status=304)
        if i==3:
            break
    yield poll('Protocol',NOW-40*M,[item('Protocol','solar','Network halt under investigation',PAIRS[2])])
    for name in ('Venue','Regulator'):
        yield poll(name,NOW-30*M,[],status=304)
    yield poll('Wire',NOW-25*M,[item('Wire','stable','Stablecoin depeg reported','All')])
    yield poll('Bulletin',NOW-21*M,[item('Bulletin','stable','Stablecoin lost its peg','All')])
    yield poll('Wire',NOW-15*M,[item('Wire','listing','Market listing review announced',PAIRS[0])])
    for name in ('Venue','Regulator'):
        yield poll(name,NOW-15*M,[],status=304)
    yield poll('Regulator',NOW-8*M,[item('Regulator','rate','Policy rate decision published','All')])
    yield poll('Venue',NOW-5*M,[],status=304)
    yield poll('Bulletin',NOW-3*M,[],status=503)


def market_fixture():
    # Generated before the study. No external price source or prediction.
    from random import Random
    rng=Random(813)
    for pair,price in zip(PAIRS,(7400000,260000,12500)):
        for hour in range(-100*24,0):
            price*=1+rng.uniform(-.005,.005)
            yield dict(pair=pair,received=NOW+hour*H,mid=round(price,2),
                       spread=round(price*rng.uniform(.0002,.0007),2),depth=rng.randint(400,1800))


def observed_rows(path,now):
    """Take first eligible received quote per UTC hour from the observed fixture store."""
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        current={}
        for pair,t,body in db.execute('SELECT pair,received,body FROM quotes WHERE received<=? ORDER BY received,id',(now,)):
            if pair not in PAIRS or current.get(pair)==t//H:
                continue
            book=decode(body)
            if not book['event']<=book['received']==t:
                raise ValueError('misdated market input')
            current[pair]=t//H
            depth=min(sum(price*qty for price,qty in book[side]) for side in ('asks','bids'))
            yield dict(pair=pair,received=t,mid=float(book['mid']),spread=float(book['spread']),depth=float(depth))


def process(db,receipts,rows,now):
    lab=Desk(db)
    with db:
        for r in receipts:
            lab.ingest(r)
    timeline=[lab.snapshot(now-i*H) for i in range(24,-1,-1)]
    current=timeline[-1]
    counts={p:sum(s['veto'][p]['state']== 'BLOCK' for s in timeline[:-1]) for p in PAIRS}
    unknown={p:sum(s['veto'][p]['state']=='UNKNOWN' for s in timeline[:-1]) for p in PAIRS}
    studies=study(current['events'],rows,now)
    changes={s['as_of']:s for s in timeline}
    for r in receipts:
        t=r['received']
        if t<=now and t not in changes:
            changes[t]=lab.snapshot(t)
    with db:
        db.executemany('INSERT INTO snapshots VALUES(?,?)',[(t,encode(s)) for t,s in changes.items()])
        db.executemany('INSERT INTO studies(body) VALUES(?)',[(encode(r),) for r in studies])
    return current|dict(blocked_hours=counts,unknown_hours=unknown,studies=studies,
                        silent=lab.snapshot(now+40*M)['veto'])


def replay(folder,db):
    raw=(folder/'raw.json').read_text()
    if digest(raw)!=(folder/'raw.sha256').read_text():
        raise ValueError('raw news checksum mismatch')
    data=json.loads(raw)
    if data['config_hash']!=CONFIG_HASH:
        raise ValueError('news rules changed')
    if json.loads((folder/'registry.json').read_text())!=json.loads(encode(CONFIG)):
        raise ValueError('registry drift')
    return process(db,data['receipts'],data['rows'],data['now'])


def load(folder):
    """Accept only fixture reports reproducible under this revision."""
    with closing(sqlite3.connect(':memory:')) as db:
        data=replay(Path(folder),db)
        path=(Path(folder)/'news.db').resolve().as_uri()+'?mode=ro&immutable=1'
        with closing(sqlite3.connect(path,uri=True)) as stored:
            stored.execute('PRAGMA trusted_schema=OFF')
            for table in ('polls','revisions','snapshots','studies'):
                query='SELECT * FROM '+table+' ORDER BY rowid'
                if stored.execute(query).fetchall()!=db.execute(query).fetchall():
                    raise ValueError('derived news table drift')
    if encode(data)!=(Path(folder)/'report.json').read_text():
        raise ValueError('news report mismatch')
    return data


def demo(folder=None):
    inputs=dict(receipts=list(fixtures()),rows=list(market_fixture()),now=NOW,config_hash=CONFIG_HASH)
    if folder is None:
        with closing(sqlite3.connect(':memory:')) as db:
            return process(db,inputs['receipts'],inputs['rows'],NOW)
    return build(folder,**inputs)


def build(folder,receipts,rows,now,config_hash=CONFIG_HASH):
    """Persist a synthetic run from caller-supplied local records."""
    if config_hash!=CONFIG_HASH:
        raise ValueError('invalid news configuration')
    inputs=dict(receipts=list(receipts),rows=list(rows),now=now,config_hash=config_hash)
    root=Path(folder)
    root.mkdir(parents=True,exist_ok=False)
    raw=encode(inputs)
    immutable(root/'raw.json',raw)
    immutable(root/'raw.sha256',digest(raw))
    immutable(root/'registry.json',encode(CONFIG))
    with closing(sqlite3.connect(root/'news.db')) as db:
        data=replay(root,db)
    immutable(root/'report.json',encode(data))
    return load(root)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    result=(load if args.verify else demo)(args.folder)
    print('Synthetic news report',digest(encode(result)))
