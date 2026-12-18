"""Frozen, non-executable grammar. All indicators stop at the signal close."""
from math import log
from statistics import mean,stdev,median,pstdev
from desk.market import D, PAIRS
from desk.engine import DAY
from desk.fixtures import digest,encode
from datetime import datetime,timezone
from calendar import monthrange

LOOKBACKS=(5,10,20,50)
FAMILIES=('breakout','trend','reversion','momentum','volume','quiet')
REFERENCES=[['breakout',20],['trend',10],['reversion',20]]


def rule(clauses,join='AND'):
    if not 1<=len(clauses)<=3 or join not in ('AND','OR') or any(
        f not in FAMILIES or k not in LOOKBACKS for f,k in clauses):
        raise ValueError('outside grammar')
    body=dict(clauses=clauses,join=join,hold=10,regimes=['up-high','up-low','down-high','down-low'],
              exit='protective stop or ten closes',invalidation='any failed screen',
              rationale='Continuation after strength or recovery after dislocation. Volume and volatility restrict liquidity regimes.',
              critic='Shared market beta, thin depth and serial clustering may explain apparent returns.')
    return body|dict(version=digest(encode(body)))


def manifest():
    proposals=[rule([v]) for v in REFERENCES]
    for family in FAMILIES[:4]:
        for k in LOOKBACKS:
            if [family,k] not in REFERENCES:
                proposals.append(rule([[family,k]]))
            for filt in ('volume','quiet'):
                for j in LOOKBACKS:
                    proposals.append(rule([[family,k],[filt,j]]))
    return proposals


def neighbors(r):
    for idx,(f,k) in enumerate(r['clauses']):
        for j in LOOKBACKS:
            if abs(LOOKBACKS.index(j)-LOOKBACKS.index(k))==1:
                clauses=r['clauses'].copy()
                clauses[idx]=[f,j]
                yield rule(clauses,r['join'])


def indicators(rows):
    close=[r['close'] for r in rows]
    if any(min(r['low'],r['open'],r['close'])<=0 or r['high']<max(r['open'],r['close'])
           or r['low']>min(r['open'],r['close']) or r['volume']<0 for r in rows):
        raise ValueError('invalid candle')
    returns=[0]+[log(b/a) for a,b in zip(close,close[1:])]
    vols=[pstdev(returns[max(0,i-19):i+1]) for i in range(len(rows))]
    out={}
    for i in range(219,len(rows)):
        row=rows[i]
        if row['event']-rows[i-219]['event']!=219*DAY:
            continue
        c=close[i]
        trend='up' if c>mean(close[i-49:i+1]) else 'down'
        vol='high' if vols[i]>median(vols[i-180:i]) else 'low'
        tr=sum(max(rows[t]['high'],close[t-1])-min(rows[t]['low'],close[t-1]) for t in range(i-13,i+1))
        flags=set()
        for k in LOOKBACKS:
            past=close[i-k:i]
            checks=(c>max(v['high'] for v in rows[i-k:i]),
                    mean(close[i-k+1:i+1])>mean(close[i-49:i+1]) and mean(past)<=mean(close[i-50:i]),
                    c<mean(past)-2*stdev(past),c>past[0],
                    row['volume']>mean(v['volume'] for v in rows[i-k:i]),
                    vols[i]<mean(vols[i-k:i]))
            flags.update((f,k) for f,v in zip(FAMILIES,checks) if v)
        out[row['event']]=dict(stop=tr/7/c,regime=trend+'-'+vol,flags=flags,close=c,end=row['event'])
    return out


def matches(r,signal):
    return signal['regime'] in r['regimes'] and (all if r['join']=='AND' else any)(
        tuple(v) in signal['flags'] for v in r['clauses'])


def months_before(t,n):
    d=datetime.fromtimestamp(t/1000,timezone.utc)
    y,m=divmod(d.year*12+d.month-1-n,12)
    return int(d.replace(year=y,month=m+1,day=min(d.day,monthrange(y,m+1)[1])).timestamp()*1000)


class Panel:
    def __init__(self,bars,rules,costs):
        self.rules,self.costs=rules,costs
        self.rows={}
        self.signals={}
        for p in PAIRS:
            data=bars[p]
            self.rows[p]={v['event']:v for v in data}
            if list(self.rows[p])!=[r['event'] for r in data] or any(
                    b['event']-a['event']!=DAY for a,b in zip(data,data[1:])):
                raise ValueError('unaligned or missing history')
            self.signals[p]=indicators(data)
        self.start=max(min(v) for v in self.signals.values())
        self.end=min(max(v) for v in self.signals.values())
        if self.end%DAY or self.start>months_before(self.end,12):
            raise ValueError('need 220 bars plus twelve aligned months')
        self.edges=[months_before(self.end,i) for i in (6,4,2,0)]
        self.windows=list(zip(self.edges,self.edges[1:]))
