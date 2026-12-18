"""Structured, inert source registry and falsifiable predictions. No generated actions."""
from desk.fixtures import digest,encode,decode
from desk.market import PAIRS,D
from desk.engine import DAY
import sqlite3


MATERIAL={'suspension','delisting','maintenance','chain_halt','security_incident','regulatory_action','protocol_upgrade'}


def clear(poll,pair,now):
    return bool(poll and poll.get('success') and poll.get('states',{}).get(pair)=='CLEAR'
                and 0<=now-poll['source_received']<=1800000)


class Registry:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS feeds(name TEXT PRIMARY KEY, official INTEGER, required INTEGER);
          CREATE TABLE IF NOT EXISTS polls(name TEXT,t INTEGER,success INTEGER,count INTEGER);
          CREATE TABLE IF NOT EXISTS claims(origin TEXT,name TEXT,pair TEXT,claim TEXT,
                   direction INTEGER,seen INTEGER,source TEXT,PRIMARY KEY(origin,pair,claim,direction));
          CREATE TABLE IF NOT EXISTS incidents(pair TEXT,id TEXT,name TEXT,origin TEXT,
                   seen INTEGER,resolved INTEGER, url TEXT);
          CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY,pair TEXT,expires INTEGER,
                   body TEXT,result TEXT);
        """)

    def register(self,source,official=False,required=True):
        with self.db:
            self.db.execute('INSERT INTO feeds VALUES(?,?,?)',(source,official,required))

    def poll(self,source,t,success,notices):
        if not self.db.execute('SELECT name FROM feeds WHERE name=?',(source,)).fetchone():
            raise PermissionError('unregistered feed')
        if type(success) is not bool or not isinstance(notices,list):
            raise ValueError('malformed feed')
        with self.db:
            self.db.execute('INSERT INTO polls VALUES(?,?,?,?)',(source,t,success,len(notices)))
            if success:
                for n in notices:
                    if (not isinstance(n,dict) or n.get('pair') not in PAIRS or
                            n.get('direction') not in (-1,0,1) or any(
                            not isinstance(n.get(k),str) or not n[k].strip() for k in ('claim','url','origin'))):
                        raise ValueError('invalid claim')
                    if n['claim'] in MATERIAL:
                        key=n.get('incident_id')
                        if (key is not None or n.get('resolved')) and (not isinstance(key,str) or not key.strip()):
                            raise ValueError('missing incident identifier')
                        # Unidentified alerts stay blocked pending operator review.
                        incident=encode([n['claim'],key])
                        if type(n.get('resolved',False)) is not bool:
                            raise ValueError('invalid resolution')
                        self.db.execute('INSERT INTO incidents VALUES(?,?,?,?,?,?,?)',
                            (n['pair'],incident,source,n['origin'],t,n.get('resolved',False),n['url']))
                    self.db.execute('INSERT OR IGNORE INTO claims VALUES(?,?,?,?,?,?,?)',
                        (n['origin'],source,n['pair'],n['claim'],n['direction'],t,n['url']))

    def evidence(self,pair,t):
        unknown=[v[0] for v in self.db.execute("""SELECT name FROM feeds WHERE required AND
          NOT EXISTS(SELECT 1 FROM polls WHERE polls.name=feeds.name AND success AND t BETWEEN ? AND ?)""",
          (t-1800000,t))]
        claims={}
        for origin,claim,direction,seen,url,official in self.db.execute("""SELECT origin,claim,direction,seen,source,official
                FROM claims JOIN feeds USING(name) WHERE pair=? AND seen BETWEEN ? AND ?""",(pair,t-DAY,t)):
            claims.setdefault(claim,[]).append(dict(origin=origin,direction=direction,first=seen,url=url,
                                                     official=bool(official)))
        for k,rows in list(claims.items()):
            conflict=len({v['direction'] for v in rows})>1
            credible=any(v['official'] for v in rows) or len({v['origin'] for v in rows})>=2
            claims[k]=dict(sources=rows,conflict=conflict,confirmed=credible and not conflict)
        return dict(unknown=unknown,claims=claims)

    def observe(self,pair,t,mid,market,regime,spread,depth):
        evidence=self.evidence(pair,t)
        body=dict(pair=pair,day=t//DAY,evidence=evidence,regime=regime,spread=spread,
                  depth=depth)
        key=digest(encode(body))
        direction=1 if regime.startswith('up') else -1
        body.update(registered=t,mid=mid,market=market,direction=direction,horizon=DAY,
                    hypothesis='Trend persists relative to the equal-weight market over one day',
                    confidence='exploratory trend only, source conflicts downgrade confidence',
                    falsifier='signed excess return is nonpositive',
                    critic='Shared beta, liquidity changes and syndication can explain the observation. Transfers do not imply buying.')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO queue VALUES(?,?,?,?,NULL)',(key,pair,t+DAY,encode(body)))
            for idx,expires,raw in self.db.execute('SELECT id,expires,body FROM queue WHERE pair=? AND expires<=? AND result IS NULL',(pair,t)):
                prior=decode(raw)
                score=prior['direction']*(mid/prior['mid']-market/prior['market'])
                self.db.execute('UPDATE queue SET result=? WHERE id=?',
                    ('unknown' if expires<t else 'pass' if score>0 else 'failed',idx))
        return key


def refresh(registry,folder,feeds,now):
    """A malformed experimental feed cannot interrupt the primary run."""
    try:
        return _refresh(registry,folder,feeds,now)
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError,ArithmeticError,sqlite3.Error):
        return dict(kind='poll',success=False,unresolved=True,received=now,
                    states={p:'UNKNOWN' for p in PAIRS},reason='feed error')


def _refresh(registry,folder,feeds,now):
    from pathlib import Path
    if not feeds:
        return dict(kind='poll',success=False,unresolved=True)
    for source,official in feeds.items():
        if not registry.db.execute('SELECT 1 FROM feeds WHERE name=?',(source,)).fetchone():
            registry.register(source,official)
        file=Path(folder)/(digest(source)+'.json')
        if not file.exists():
            continue
        with file.open('rb') as f:
            data=f.read(2000001)
        if len(data)>2000000:
            raise ValueError('oversize feed')
        record=decode(data.decode())
        if not isinstance(record,dict) or type(record.get('received')) is not int:
            raise ValueError('invalid poll time')
        last=registry.db.execute('SELECT max(t) FROM polls WHERE name=?',(source,)).fetchone()[0]
        t=record['received']
        if t<=now and (last is None or t>last):
            registry.poll(source,t,record['success'],record['notices'])
    stamps=dict(registry.db.execute("""SELECT feeds.name,max(p.t) FROM feeds LEFT JOIN polls p
        ON feeds.name=p.name AND p.success AND p.t<=? WHERE required GROUP BY feeds.name""",(now,)))
    fresh=bool(stamps) and all(t is not None and now-t<=1800000 for t in stamps.values())
    states={}
    for pair in PAIRS:
        # Only an explicit official resolution closes the matching incident.
        # Equal timestamps favor the block. A quiet poll never resolves an event.
        active=registry.db.execute("""SELECT i.id FROM incidents i JOIN feeds f ON i.name=f.name
            WHERE i.pair=? AND i.seen<=? AND NOT i.resolved AND NOT EXISTS (
                SELECT 1 FROM incidents r JOIN feeds s ON r.name=s.name
                WHERE r.pair=i.pair AND r.id=i.id AND s.official AND r.resolved
                AND r.seen>i.seen AND r.seen<=?)
            GROUP BY i.id HAVING max(f.official) OR count(DISTINCT i.origin)>=2""",
            (pair,now,now)).fetchone()
        states[pair]='BLOCK' if active else 'CLEAR' if fresh else 'UNKNOWN'
    return dict(kind='poll',success=fresh,states=states,
                received=now,source_received=min(stamps.values()) if fresh else None,
                unresolved=any(v!='CLEAR' for v in states.values()))
