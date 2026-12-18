"""Single-writer prospective simulation from normalized observations and local clocks."""
import fcntl
import sqlite3
from pathlib import Path
import time
from copy import deepcopy
from desk.engine import DAY,initial,apply,gap
from desk.fixtures import digest,encode,decode,immutable
from desk.market import PAIRS,D,Refused,aggregate,size
from .rules import matches,indicators
from .statistics import assess,HORIZONS
from .rolling import Trailing
from .intelligence import clear
from .protocol import fingerprint

BOOKS={'primary':2000,'scaling':1000,'reserve':2000,'news':2000}


def freeze(root,version,start,horizon,seed,setup,daily,history,costs,*,synthetic=True,
           ceiling=True,authorization=None):
    if start%DAY or horizon not in HORIZONS or min(setup,daily)<0:
        raise ValueError('invalid commitment')
    if not synthetic:
        from .validation import verify_record
        verify_record(authorization,version,start,horizon,history,costs,seed,setup,daily)
        if start<=time.time_ns()//1000000:
            raise ValueError('unseen dates required')
    if any(len(history[p])<220 or history[p][-1]['event']>start for p in PAIRS):
        raise ValueError('invalid warmup')
    root.mkdir(mode=0o700)
    record=dict(rule=version,start=start,end=start+horizon*DAY,seed=seed,setup=setup,
                daily=daily,synthetic=synthetic,ceiling=ceiling or synthetic,
                history=history,costs=costs,decision_delay_ms=0 if synthetic else 60000,code=fingerprint(),sources=list(PAIRS))
    immutable(root/'commitment.json',encode(record))
    db=sqlite3.connect(root/'events.sqlite')
    with db:
        db.execute('CREATE TABLE log(idx INTEGER PRIMARY KEY, raw TEXT, result TEXT, hash TEXT)')
        db.execute('CREATE TABLE head(id INTEGER PRIMARY KEY,hash TEXT)')
        db.execute('INSERT INTO head VALUES (1,?)',(digest(encode(record)),))
    db.close()


class Run:
    def __init__(self,root):
        self.lock=(root/'commitment.json').open()
        fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        raw=self.lock.read()
        self.cfg=decode(raw)
        if self.cfg['code']!=fingerprint():
            raise ValueError('code changed')
        self.head=digest(raw)
        self.db=sqlite3.connect((root/'events.sqlite').resolve().as_uri()+'?mode=rw',uri=True)
        if self.db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise ValueError('ledger corruption')
        self.db.execute('PRAGMA synchronous=FULL')
        self.books={k:initial(v,k=='reserve') for k,v in BOOKS.items()}
        self.bars=deepcopy(self.cfg['history'])
        self.last_revision={}
        self.costs=self.cfg['costs']
        self.trailing=Trailing()
        self.marks={k:[D(v)] for k,v in BOOKS.items()}
        self.failures=[]
        self.reports=None
        self.news=None
        self.last=self.cfg['start']-30*DAY
        self.due=self.cfg['start']
        self.liquidating=False
        self.decision_at=None
        self.expenses={}
        self.index=0
        for idx,raw,result,h in self.db.execute('SELECT * FROM log ORDER BY idx'):
            if (idx!=self.index or digest(self.head+raw+result)!=h or
                    encode(self.process(decode(raw)))!=result):
                raise ValueError('forward replay mismatch')
            self.index+=1
            self.head=h
        if self.db.execute('SELECT hash FROM head WHERE id=1').fetchone()!=(self.head,):
            raise ValueError('missing state')

    def close(self):
        self.db.close()
        self.lock.close()

    def append(self,e):
        raw=encode(e)
        try:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                result=encode(self.process(decode(raw)))
                h=digest(self.head+raw+result)
                self.db.execute('INSERT INTO log VALUES(?,?,?,?)',(self.index,raw,result,h))
                self.db.execute('UPDATE head SET hash=? WHERE id=1',(h,))
            self.index+=1
            self.head=h
            return decode(result)
        except BaseException:
            self.close()
            raise

    def fail(self,reason):
        if reason not in self.failures:
            self.failures.append(reason)

    def decide(self,t,close=None):
        close=t if close is None else close
        if not self.cfg['synthetic']:
            table=self.trailing.bands(t)
            if table is None:
                self.fail('missing prior 30 days of costs')
                self.costs={p:[] for p in PAIRS}
            else:
                self.costs=table
        options=[]
        audit={}
        for p in PAIRS:
            rows=self.bars[p][-220:]
            if not rows or rows[-1]['event']!=close or any(b['event']-a['event']!=DAY for a,b in zip(rows,rows[1:])):
                self.fail('missing candle')
                continue
            signal=indicators(rows)[close]
            signal['end']=t
            flags=signal.pop('flags')
            proposal=matches(self.cfg['rule'],signal|dict(flags=flags))
            for s in self.books.values():
                apply(s,dict(kind='bars',pair=p,signal=signal,now=t))
            b=self.books['primary']['latest'].get(p)
            audit[p]=dict(regime=signal['regime'],proposal=proposal,
                          candles_sha256=digest(encode(rows)))
            if not b or t-b['event']+b['uncertainty']>10000:
                self.fail('missing decision quote')
                continue
            audit[p]['spread']=b['asks'][0][0]-b['bids'][0][0]
            if proposal:
                try:
                    flat=self.books['primary']
                    plan=size(b,flat['rules'][p],signal['stop'],flat['cash'],flat['equity'] or D(0),self.costs[p])
                    options.append((plan['cost'],p))
                except (KeyError,Refused) as exc:
                    audit[p]['refused']=str(exc)
        for name,s in self.books.items():
            if s['position'] and t//DAY-s['position']['opened']//DAY>=10:
                apply(s,dict(kind='scheduled',now=t))
            if not options:
                continue
            _,pair=min(options)
            if name=='news' and not clear(self.news,pair,t):
                audit[name]='veto'
                continue
            audit[name]=apply(s,dict(kind='entry',now=t,pair=pair,decision=str(t),costs=self.costs[pair]))
        return audit

    def terminal(self,t):
        n=(self.cfg['end']-self.cfg['start'])//DAY
        costs=[self.cfg['daily']+self.expenses.get(i,D(0)) for i in range(n)]
        results={}
        for name,s in self.books.items():
            missing=self.failures+s['gaps']
            if self.cfg['ceiling'] or name in ('reserve','news'):
                missing=missing+['observation only']
            if s['position']:
                missing=missing+['open exposure']
            if len(self.marks[name])!=n+1 or None in self.marks[name]:
                results[name]=dict(level='R0' if s['retired'] else 'R1',reasons=missing+['missing daily marks'])
            else:
                results[name]=assess(self.marks[name],costs,self.cfg['setup'],s['trades'],
                        missing,['retirement'] if s['retired'] else [],self.cfg['seed'])
        for name,s in self.books.items():
            results[name].update(available_cash=s['cash'],withheld=s['withheld'],fees=s['fees'],
                skipped=s['skipped'],trades=len(s['trades']),
                mean_net_r=sum(v['net_r'] for v in s['trades'])/len(s['trades']) if s['trades'] else None)
        self.reports=results
        return results

    def process(self,e):
        now=e['now']
        if now<self.last:
            raise ValueError('nonmonotonic time')
        end=self.cfg['end']
        audit={}
        if now>self.last+2000 and any(s['position'] for s in self.books.values()):
            for s in self.books.values():
                gap(s,'watchdog gap')
        if now>=end-32000 and not self.liquidating:
            if now!=end-32000:
                self.fail('late terminal liquidation')
            for s in self.books.values():
                apply(s,dict(kind='horizon',now=now))
            self.liquidating=True
        if self.decision_at is not None and now>self.decision_at+250:
            self.fail('missed decision')
            self.decision_at=None
        while self.due<now and self.due<=end:
            self.fail('missed scheduled record')
            self.due+=DAY
        if now>end and self.reports is None:
            audit['terminal']=self.terminal(now)
        for item in e.get('inputs',[]):
            if item.get('received',now)>now:
                raise ValueError('future receipt')
            kind=item['kind']
            if kind=='candle':
                r=item['bar']
                received=item.get('received',now)
                if r['event']>received or r['event']%DAY:
                    raise ValueError('unclosed candle')
                # Freeze each prospective close at its scheduled decision.
                # Later versions remain in the log but never rewrite signals.
                p=item['pair']
                rows=self.bars[p]
                close=r['event']
                if close>=self.cfg['start'] and (
                        now>close+self.cfg['decision_delay_ms'] or
                        (close<self.due and self.decision_at is None)):
                    continue
                if close>rows[-1]['event']:
                    rows.append(r)
                    self.last_revision[p]=received
                elif close==rows[-1]['event'] and close>=self.cfg['start'] and received>=self.last_revision.get(p,0):
                    rows[-1]=r
                    self.last_revision[p]=received
            elif kind=='poll':
                self.news=item
            elif kind=='expense':
                i=(now-self.cfg['start'])//DAY
                if item['amount']<0:
                    raise ValueError('negative expense')
                self.expenses[i]=self.expenses.get(i,D(0))+item['amount']
            elif kind=='baseline' and now<self.cfg['start']:
                from desk.market import validate, check_book
                b,r=item['book'],item['rules']
                from .feasibility import validate_status
                validate_status(r,b['pair'],b['received'])
                if b['received']>now:
                    raise ValueError('invalid baseline')
                validate(r,b['received'])
                check_book(b,b['received'],None,r)
                self.trailing.add(b,r)
            elif kind in ('book','status','rules','pause','outage','restart'):
                for name,s in self.books.items():
                    audit.setdefault(name,[]).append(apply(s,item|dict(now=now)))
                if kind=='book':
                    s=self.books['primary']
                    if s['latest'].get(item['pair'],{}).get('id')==item['id']:
                        self.trailing.add(item,s['rules'][item['pair']])
            else:
                raise ValueError('denied input')
        for s in self.books.values():
            apply(s,dict(kind='tick',now=now))
        if now==self.due and now<=end:
            if now>self.cfg['start']:
                for name,s in self.books.items():
                    if s['position'] and s['opening'] is None:
                        if s['equity'] is not None and s['position']['valid_until']>=now:
                            s['opening']=s['equity']
                            s['daily']=False
                        else:
                            gap(s,'unverified opening')
                    self.marks[name].append(s['equity'])
            if now<end:
                self.decision_at=now+self.cfg['decision_delay_ms']
            elif self.reports is None:
                audit['terminal']=self.terminal(now)
            self.due+=DAY
        if self.decision_at is not None and now>=self.decision_at:
            audit['decision']=self.decide(now,self.decision_at-self.cfg['decision_delay_ms'])
            self.decision_at=None
        self.last=now
        audit['balances']={k:[s['cash'],s['equity'],s['fees'],s['manual'],s['exit'],
                             s['position'],s['retired'],s['daily'],s['withheld']] for k,s in self.books.items()}
        audit['failures']=list(self.failures)
        return audit
