"""Selection-grade history. A timestamp indexes the close, never its future open."""
from collections import Counter,defaultdict
from statistics import mean,stdev
from desk.market import PAIRS,D,Refused
from desk.engine import DAY
from .rules import matches
from .statistics import annual, drawdown, DELTA


def allocate(price,stop,capital,rules,bands,limit=None):
    if not 0<stop<1 or not rules.get('active'):
        raise Refused('stop or status')
    lot=rules['lot']
    tick=rules['tick']
    if price%tick:
        raise Refused('tick')
    budget=capital*D('.005')
    for ceiling,c in reversed(bands):
        if c<0 or c>stop/4:
            continue
        q=min(ceiling/price,capital/5/(1+c/2)/price,budget/(stop+c)/price,
              limit if limit is not None else capital/price)//lot*lot
        if q<rules['min_qty'] or q*(price*(1-stop)//tick*tick)*(1-c/2)<rules['minimum']:
            continue
        n=q*price
        actual=next(cost for band,cost in bands if band>=n)
        if actual<=stop/4 and n*(stop+actual)<=budget and n*(1+actual/2)<=capital/5:
            return dict(qty=q,cost=actual,risk=n*(stop+actual),stop=stop,
                        breakeven=actual/(actual+stop))
    raise Refused('cost, size or stop minimum')


def proposals(panel,rule,start,end):
    return {(p,t) for p in PAIRS for t in range(start,end,DAY)
            if matches(rule,panel.signals[p][t])}


def replay(panel,start,end,signals,mode='base',omit=None,blackout=(),missing=(),delay=0,
           capital=D(2000),daily=D(0),setup=D(0)):
    cash=capital
    equity=[cash]
    trades=[]
    rejects=Counter()
    held=None
    retired=False
    blocked=False
    peak=cash
    series=[]
    exposure=Counter()
    valid=True
    for t in range(start,end,DAY):
        closed=False
        prev=equity[-1]
        signal_time=t-delay*DAY
        wanted=[p for p in PAIRS if p!=omit and signal_time>=start and (p,signal_time) in signals]
        if held or retired or blocked or t in blackout or t in missing:
            rejects['occupied, halted or unavailable']+=len(wanted)
        else:
            options=[]
            for p in wanted:
                sig=panel.signals[p][signal_time]
                try:
                    plan=allocate(sig['close'],sig['stop'],cash,panel.rules[p],panel.costs[mode][p])
                    options.append((plan['cost'],p,plan))
                except Refused as exc:
                    rejects[str(exc)]+=1
            if options:
                _,p,plan=min(options)
                rejects['tie']+=len(options)-1
                price=panel.rows[p][t+DAY]['open']
                try:
                    plan=allocate(price,plan['stop'],cash,panel.rules[p],panel.costs[mode][p],plan['qty'])
                    buy=plan['qty']*price
                    debit=(buy*(1+plan['cost']/2)).quantize(D('.00000001'),rounding='ROUND_CEILING')
                    cash-=debit
                    held=dict(**plan,pair=p,entry=t,buy=buy,debit=debit,
                              trigger=price*(1-plan['stop']),pending=False)
                except Refused as exc:
                    rejects[str(exc)]+=1
        exposed=bool(held)
        mark=cash
        if held:
            p=held['pair']
            exposure[p]+=1
            bar=panel.rows[p][t+DAY]
            age=(t-held['entry'])//DAY
            forced=t+DAY==end
            exit_price=None
            reason=None
            if t in missing:
                held['pending']=True
                if forced:
                    valid=False
            elif held['pending'] or age>=10:
                exit_price,reason=bar['open'],'delayed' if held['pending'] else 'timed'
            elif bar['low']<=held['trigger']:
                exit_price,reason=min(bar['open'],held['trigger']),'stop'
            elif forced:
                exit_price,reason=bar['close'],'boundary'
            qty=held['qty']
            sale=qty*(exit_price or bar['close'])
            credit=(sale*(1-held['cost']/2)).quantize(D('.00000001'),rounding='ROUND_FLOOR')
            mark=cash+credit
            if exit_price is not None:
                if credit<panel.rules[p]['minimum']:
                    held['pending']=True
                    valid=False
                else:
                    cash=mark
                    net=credit-held['debit']
                    gross=sale-held['buy']
                    trades.append(dict(**held,exit=t+DAY,sale=sale,net=net,gross=gross,
                                  friction=gross-net,net_r=net/held['risk'],gross_r=gross/held['risk'],
                                  reason=reason,duration=age+int(reason not in ('timed','delayed'))))
                    held=None
                    closed=True
        equity.append(mark)
        peak=max(peak,mark)
        retired=retired or mark<=peak*D('.95')
        if retired and held:
            held['pending']=True
        # Daily decisions occur at the next verified UTC opening.
        blocked=mark<=0
        series.append(((mark-prev-daily)/capital,int(exposed),int(closed)))
    result=equity[-1]-capital-daily*len(series)-setup
    return dict(series=series,equity=equity,net=result,drawdown=drawdown(equity),
                trades=trades,rejections=dict(rejects),exposure=dict(exposure),
                eligible=len(signals),valid=valid and not held and not retired,
                turnover=sum(t['buy']+t['sale'] for t in trades)/capital)


def summarize(runs,capital=D(2000)):
    trades=sum([r['trades'] for r in runs],[])
    series=sum([r['series'] for r in runs],[])
    equity=[capital]
    for r in runs:
        base=equity[-1]
        equity.extend(base+v-capital for v in r['equity'][1:])
    attrib={p:sum((t['net'] for t in trades if t['pair']==p),D(0)) for p in PAIRS}
    gross=[t['gross_r'] for t in trades]
    interval=None
    if len(gross)>1:
        margin=D('1.96')*stdev(gross)/D(len(gross)).sqrt()
        interval=[mean(gross)-margin,mean(gross)+margin]
    return dict(cycles=len(trades),net=sum(r['net'] for r in runs),eligible=sum(r['eligible'] for r in runs),
            rejections=dict(sum((Counter(r['rejections']) for r in runs),Counter())),
            days=len(series),annual=annual(len(trades),len(series)),
            invested=sum(s[1] for s in series)/len(series),assets=attrib,
            exposure=dict(sum((Counter(r['exposure']) for r in runs),Counter())),
            holds=dict(Counter(str(t['duration']) for t in trades)),
            forced=sum(t['reason']=='boundary' for t in trades),
            turnover=sum(r['turnover'] for r in runs),gross_interval_approx=interval,
            drawdown=max(drawdown(equity),max(r['drawdown'] for r in runs)),
            valid=all(r['valid'] for r in runs),
            **{key:mean(t[key] for t in trades) if trades else None
               for key in ('gross_r','net_r','breakeven','risk','friction')})


def windows(panel,r,**kwargs):
    return [replay(panel,a,b,proposals(panel,r,a,b),**kwargs) for a,b in panel.windows]


def reference(panel,r,daily=D(0),setup=D(0),capital=D(2000)):
    full=summarize([replay(panel,panel.start,panel.end,proposals(panel,r,panel.start,panel.end),
                           daily=daily,setup=setup,capital=capital)],capital)
    runs=windows(panel,r,daily=daily,capital=capital)
    validation=summarize(runs,capital)
    validation['net']-=setup
    freq=min(validation['annual'],full['annual'])
    hurdle=None
    if freq and validation['risk']:
        hurdle=((DELTA*capital+daily)*365+setup)/D(str(freq))/validation['risk']+validation['breakeven']
    return dict(rule=r,full=full,validation=validation,frequency=freq,hurdle_gross_r=hurdle,
                annual_hurdle=DELTA*capital*365,windows=[v['series'] for v in runs],
                cluster14=max(sum(v[2] for v in w['series'][i:i+14])
                              for w in runs for i in range(len(w['series']))))
