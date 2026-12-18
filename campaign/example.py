"""Repeatable synthetic coverage and history for integration tests."""
from random import Random
from desk.fixtures import book,rules
from desk.engine import DAY
from desk.market import D,PAIRS

START=20000*DAY
TICK=D('.01')


def history(seed=33,scenario='ordinary'):
    out={}
    for i,p in enumerate(PAIRS):
        rng=Random(seed*3+i)
        price=D(100)
        rows=[]
        vol=.02
        for j in range(620):
            t=START+(j-589)*DAY
            op=price
            shock=rng.gauss(0,1)
            if scenario=='persistent':
                vol=.003+.75*vol+.16*abs(shock)*vol
            drift={'ordinary':.0003,'reversal':.009*(-1)**(j//25),
                   'positive':.018,'cluster':.02 if 480<=j<494 else 0}.get(scenario,0)
            price=max(D(1),(op*D(str(1+drift+shock*vol))).quantize(TICK))
            rows.append(dict(event=t,open=op,close=price,high=max(op,price)*D('1.04'),
                        low=min(op,price)*D('.96'),volume=D(rng.randint(10,100))))
        out[p]=rows
    return out


def venue():
    return {p:rules(pair=p,minimum=D(10),received=START,effective=START) for p in PAIRS}


def samples(skip=()):
    for p,r in venue().items():
        for i in range(43200):
            if (p,i) in skip:
                continue
            t=START+i*60000
            yield book(pair=p,id=i,sequence=i,event=t,received=t,now=t),r|dict(received=t)


def bands():
    return {m:{p:[[D(800),D(c)]] for p in PAIRS}
            for m,c in [('base','.013'),('stress','.026')]}
