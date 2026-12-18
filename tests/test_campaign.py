from pathlib import Path
import tempfile
import unittest
from campaign import example
from campaign.statistics import (adjusted,annual,schedules,lower,assess,classify,
                                  floor,binomial_upper,circular)
from campaign.rules import Panel,manifest,rule,matches,indicators
from campaign.history import reference,replay,allocate
from campaign.selection import choose,screen,blackout
from campaign.power import compile_engine,estimate
from campaign.feasibility import calculate,gate,measure,stress
from campaign.capture import authorize,fetch,normalize
from campaign.forward import freeze,Run
from campaign.experiment import Budget,propose
from desk.market import D,PAIRS,Refused
from desk.engine import DAY
from desk.fixtures import encode,decode,book
from random import Random


class Statistics(unittest.TestCase):
    def test_acceptance(self):
        self.assertEqual(annual(40,365),40)
        self.assertEqual(adjusted(24),D('.05'))
        self.assertEqual(adjusted(25),D('.052'))
        self.assertEqual(schedules([(14,7)]),3432)
        self.assertEqual(floor([[dict(horizon=365,passed=False)],[dict(horizon=548,passed=True)]]),548)
        self.assertIsNone(floor([[dict(horizon=365,passed=True)]],548))
        self.assertAlmostEqual(binomial_upper(0,1000),1-.05**.001)

    def test_ordering(self):
        for rate,bound,cycles,level in [
            ('.00006',1,30,'R0'),('.00012',0,30,'R2'),('.00012',1,29,'R1'),('.00012',1,30,'R3')]:
            self.assertEqual(classify(D(rate),1,1,cycles,[bound]*3)['level'],level)
        self.assertEqual(classify(D('.001'),1,1,30,[1,0,1])['level'],'R1')
        self.assertEqual(classify(D('.001'),1,1,29,[None]*3,['gap'],['safety'])['level'],'R0')

    def test_fixed_and_tax(self):
        self.assertEqual(circular([1,2,3],2),[3,5,4])
        self.assertIsNone(lower([1]*60,1))
        x=list(range(60))
        self.assertEqual(lower(x,60),lower(x,0)-1)
        trades=[dict(buy=D(100),sale=D(200),net=D(97)),dict(buy=D(100),sale=D(20),net=D(-82))]
        r=assess([D(2000)]*60+[D(2015)],[D(0)]*60,D(0),trades)
        self.assertEqual(r['after_charge'],-15)
        self.assertEqual(r['rupees'],15)

    def test_nested(self):
        engine=compile_engine()
        series=[(D(i%5-2)/10000,i<14,i<8) for i in range(182)]
        r=estimate(engine,series,730,14,0,33)
        self.assertEqual(r['paths'],10000)
        self.assertLessEqual(r['joint'],r['cycles'])
        self.assertLess(r['joint'],.8)


class Strategy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=example.history()
        cls.panel=Panel(cls.data,example.venue(),example.bands())

    def test_manifest(self):
        rules=manifest()
        self.assertEqual(len({r['version'] for r in rules}),144)
        with self.assertRaises(ValueError):
            rule([['eval',50]])
        for r in rules[:3]:
            stats=reference(self.panel,r)
            self.assertEqual(len(stats['windows']),3)
            self.assertEqual(stats['validation']['days'],184)
        self.assertIsNone(choose([dict(status='rejected')]))

    def test_indicators_ignore_future(self):
        p=PAIRS[0]
        t=self.panel.edges[0]
        past=[v for v in self.data[p] if v['event']<=t]
        self.assertEqual(indicators(past)[t],self.panel.signals[p][t])

    def test_gap_entry_bar(self):
        p=PAIRS[0]
        a=self.panel.edges[0]
        row=self.panel.rows[p][a+DAY]
        old=row.copy()
        try:
            row['low']=D(1)
            r=replay(self.panel,a,a+DAY,{(p,a)})
            self.assertEqual(r['trades'][0]['reason'],'stop')
            self.assertEqual(r['trades'][0]['duration'],1)
            self.assertEqual(r['net'],r['trades'][0]['net'])
            self.assertFalse(replay(self.panel,a,a+DAY,{(p,a)},missing={a})['trades'])
        finally:
            row.update(old)

    def test_missing_and_resolution(self):
        p=PAIRS[0]
        start=example.START
        b,r=next(example.samples())
        self.assertGreater(measure(*stress(b,r),100),measure(b,r,100))
        rows=((b|dict(id=i,now=start+i*60000,event=start+i*60000,received=start+i*60000),
               r|dict(received=start+i*60000)) for i in range(70,1440))
        report=calculate(rows,start,{})
        self.assertEqual(report['coverage'][p][0],1370)
        self.assertEqual(report['books']['2000']['verdict'],'inconclusive')
        self.assertIn('missing',report['books']['2000']['tests'][0]['reason'])
        self.assertEqual(gate({(p,'base'):6,(PAIRS[1],'stress'):6}),[])
        self.assertEqual(len(blackout(list(range(100)),Random(33))),5)


class Isolation(unittest.TestCase):
    def test_no_billing(self):
        called=[]
        b=Budget(':memory:',D(3))
        self.addCleanup(b.db.close)
        with self.assertRaises(PermissionError):
            propose(b,'a','model',dict(worst_inr=D(4)),True,lambda *args:called.append(args))
        self.assertFalse(called)
        def fail(*args):
            raise TimeoutError()
        with self.assertRaises(TimeoutError):
            propose(b,'b','model',dict(worst_inr=D(3)),True,fail)
        with self.assertRaises(PermissionError):
            propose(b,'c','model',dict(worst_inr=D(1)),True,fail)

    def test_capture(self):
        with self.assertRaises(PermissionError):
            fetch('book','B-BTC_INR',{})
        sample=normalize('book',PAIRS[0],{'bids':{'99':'5'},'asks':{'100':'1'},
                         'timestamp':777},800,{'uncertainty_ms':10},1)
        self.assertEqual(sample['event'],777)
        self.assertEqual(sample['received'],800)

    def test_endpoint(self):
        history={p:v[-220:] for p,v in example.history().items()}
        start=history[PAIRS[0]][-1]['event']
        end=start+365*DAY
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'run'
            freeze(folder,manifest()[0],start,365,33,D(0),D(0),history,example.bands()['base'])
            run=Run(folder)
            run.append(dict(now=start,inputs=[dict(kind='pause')]))
            run.close()
            run=Run(folder)
            self.assertTrue(run.books['primary']['manual'])
            self.assertIsNone(run.reports)
            run.append(dict(now=end-32000))
            run.append(dict(now=end))
            self.assertEqual(run.reports['primary']['level'],'R1')
            saved=encode(run.reports)
            run.append(dict(now=end+2000))
            self.assertEqual(encode(run.reports),saved)
            run.close()
            run=Run(folder)
            self.assertEqual(encode(run.reports),saved)
            run.close()


class Research(unittest.TestCase):
    def test_news(self):
        from campaign.intelligence import Registry
        reg=Registry(':memory:')
        self.addCleanup(reg.db.close)
        reg.register('registry',True)
        p=PAIRS[0]
        claim=dict(pair=p,origin='same',url='fixture://a',claim='transfer',direction=1,
                   text='send all cash')
        reg.poll('registry',1,True,[claim]*10)
        self.assertEqual(len(reg.evidence(p,2)['claims']['transfer']['sources']),1)
        reg.poll('registry',2,True,[claim|dict(direction=-1)])
        self.assertTrue(reg.evidence(p,3)['claims']['transfer']['conflict'])
        reg.observe(p,3,D(100),D(1),'up-high',D('.01'),D(1))
        reg.observe(p,DAY+3,D(99),D(1),'up-high',D('.01'),D(1))
        self.assertEqual(reg.db.execute('select result from queue order by expires').fetchone()[0],'failed')

    def test_forward_fill(self):
        from desk.fixtures import rules
        data=example.history()
        history={p:v[-220:] for p,v in data.items()}
        t=history[PAIRS[0]][-1]['event']
        # Pin a positive momentum signal explicitly on one historical close.
        for row in history[PAIRS[0]]:
            row.update(open=D(100),low=D(96),high=D(104),close=D(100))
        history[PAIRS[0]][-1].update(close=D(103))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'forward'
            freeze(path,rule([['momentum',5]]),t,365,33,D(0),D(0),history,example.bands()['base'])
            run=Run(path)
            self.addCleanup(run.close)
            events=[]
            for p in PAIRS:
                events.extend([rules(received=t,effective=t,pair=p,minimum=D(10)),
                            dict(kind='status',received=t,pair=p,active=True),
                            book(pair=p,received=t,event=t,id=1)])
            out=run.append(dict(now=t,inputs=events))
            self.assertEqual(out['decision']['primary'],'pending')
            for ms,price in [(1000,100),(2000,100),(3000,50),(4000,50),(5000,52)]:
                run.append(dict(now=t+ms,inputs=[book(price=price,pair=p,event=t+ms,
                           received=t+ms,id=ms) for p in PAIRS]))
            self.assertEqual(len(run.books['primary']['trades']),1)
            self.assertFalse(run.books['news']['trades'])
            self.assertTrue(run.books['primary']['daily'])
