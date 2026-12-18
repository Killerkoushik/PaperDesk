"""Run from the project root with PYTHONPATH=. and Python 3.12."""
from pathlib import Path
from tempfile import TemporaryDirectory
from campaign.example import history,bands
from campaign.rules import rule
from campaign.forward import Run,freeze
from campaign.intelligence import refresh,Registry
from desk.fixtures import digest,encode,rules,book
from desk.market import PAIRS,D

def verify():
    warm={p:rows[-220:] for p,rows in history().items()}
    pair=PAIRS[0]
    t=warm[pair][-1]['event']
    for bar in warm[pair]:
        bar.update(open=D(100),low=D(96),high=D(104),close=D(100))
    warm[pair][-1].update(close=D(103))
    market=[]
    for p in PAIRS:
        market.extend([rules(received=t,effective=t,pair=p,minimum=D(10)),
                       dict(kind='status',received=t,pair=p,active=True),
                       book(pair=p,received=t,event=t,id=1)])
    results=[]
    with TemporaryDirectory() as work:
        root=Path(work)
        for mode in ('healthy','blocked','missing','malformed'):
            registry=Registry(':memory:')
            folder=root/mode
            folder.mkdir()
            notices=[]
            if mode=='blocked':
                notices=[dict(origin='fixture',pair=pair,claim='suspension',incident_id='x',
                              url='fixture://notice',direction=-1)]
            if mode!='missing':
                (folder/(digest('venue')+'.json')).write_text(encode(dict(received=t,
                    success=True,notices=None if mode=='malformed' else notices)))
            poll=refresh(registry,folder,dict(venue=True),t)
            registry.db.close()
            path=folder/'run'
            freeze(path,rule([['momentum',5]]),t,365,33,D(0),D(0),warm,bands()['base'])
            run=Run(path)
            try:
                outcome=run.append(dict(now=t,inputs=market+[poll]))['decision']
                assert outcome['primary']=='pending'
                assert outcome['news']==('pending' if mode=='healthy' else 'veto')
                for ms,price in [(1000,100),(2000,100),(3000,50),(4000,50),(5000,52)]:
                    run.append(dict(now=t+ms,inputs=[book(price=price,pair=p,event=t+ms,
                               received=t+ms,id=ms) for p in PAIRS]))
                assert len(run.books['primary']['trades'])==1
                assert len(run.books['news']['trades'])==int(mode=='healthy')
                results.append(digest(encode(run.books['primary'])))
                print(mode,outcome['news'],results[-1])
            finally:
                run.close()
    assert len(set(results))==1

if __name__=='__main__':
    verify()
