import unittest
from desk.engine import initial, apply, DAY
from desk.fixtures import book, entry, rules, event, PAIR, T
from desk.market import D, size, Refused, aggregate, features, check_book


def quote(t=0,price=100,**kw):
    return book(t,price,id=t,**kw)


def ready():
    s=initial(2000)
    for e in (rules(), event('status',pair=PAIR,active=True,received=T),
              event('bars',pair=PAIR,signal=dict(end=T,stop=D('.06'),regime='up-low')),
              quote(),entry()):
        apply(s,e)
    return s


def held():
    s=ready()
    assert apply(s,quote(2000))=='bought'
    return s


class Market(unittest.TestCase):
    def test_both_legs(self):
        r=rules(minimum=D(100))
        with self.assertRaisesRegex(Refused,'stop sale'):
            size(quote(),r,D('.08'),D(2000),D(2000),entry()['costs'],D('1.01'))
        with self.assertRaises(Refused):
            size(quote(),rules(minimum=D(100),fee=D('.0118')),D('.0944'),
                 D(2000),D(2000),[[D(800),D('.0236')]])

    def test_boundaries(self):
        b=quote(bids=[[D(100),D(10)]],asks=[[D(100),D(10)]])
        p=size(b,rules(),D('.0472'),D(2000),D(2000),[[D(800),D('.0118')]])
        self.assertEqual(p['breakeven'],D('.2'))
        self.assertEqual(p['risk'],D('9.99991'))
        self.assertEqual(p['cost']/D('.0472'),D('.25'))

    def test_incomplete_rules_and_depth(self):
        for field in ('minimum','tick','precision','lot','tier','min_qty','fee','active'):
            s=ready()
            apply(s,rules(500,**{field:None}))
            self.assertTrue(apply(s,quote(2000)).startswith('invalid'))
            self.assertIsNone(s['position'])
        s=held()
        apply(s,quote(3000,bids=[[D(100),D('.01')]]))
        self.assertIsNone(s['equity'])
        self.assertIn('depth',s['exit']['causes'])

    def test_future_revision_and_missing_bars(self):
        step=3600000
        hours=[dict(event=i*step,revision=i*step,received=i*step,open=1,close=1,
                    high=2,low=1,volume=1) for i in range(1,25)]
        hours.append(dict(hours[-1],revision=DAY+1,received=DAY+1,close=2))
        self.assertEqual(aggregate(hours,24,DAY)[0]['close'],1)
        self.assertEqual(aggregate(hours,24,DAY+1)[0]['close'],2)
        self.assertEqual(aggregate(hours[1:],24,DAY),[])
        self.assertIsNone(features(aggregate(hours,24,DAY),DAY))

    def test_bad_quotes(self):
        for change in (dict(full=False),dict(bids=[]),dict(event=T-10001),
                       dict(received=T+1),dict(uncertainty=251),
                       dict(bids=[[D(101),D(1)]])):
            with self.assertRaises(Refused):
                check_book(quote(**change),T,None,rules())
        with self.assertRaises(Refused):
            check_book(quote(),T,[T,0,0],rules())

    def test_delay_and_clock(self):
        s=ready()
        apply(s,quote(2000,event=T-1000))
        self.assertIsNone(s['position'])
        self.assertEqual(apply(s,quote(2100,uncertainty=200)),'too early')
        self.assertEqual(apply(s,quote(2200,uncertainty=200)),'bought')

    def test_cancel(self):
        s=ready()
        apply(s,rules(1000,fee=D('.05')))
        self.assertIn('cancelled',apply(s,quote(2000)))
        for kind in ('restart','pause','tick'):
            s=ready()
            apply(s,event(kind,30000 if kind=='tick' else 0))
            if kind=='pause':
                apply(s,event('resume'))
            apply(s,quote(31000))
            self.assertIsNone(s['position'])
            self.assertIsNone(s['intent'])

    def test_stop_gap_and_daily(self):
        s=held()
        apply(s,event('pause',2500))
        apply(s,quote(3000,80))
        apply(s,event('scheduled',3000))
        self.assertTrue(s['daily'])
        self.assertEqual(apply(s,quote(5000,80)),'sold')
        self.assertEqual(s['trades'][0]['causes'],['stop','scheduled'])
        apply(s,quote(6000,90))
        self.assertEqual(len(s['trades']),1)
        self.assertLess(s['cash'],1980)
        self.assertTrue(s['manual'])

    def test_lot_change_and_recovery(self):
        s=held()
        apply(s,rules(3000,lot=D(1)))
        apply(s,quote(6000))
        self.assertTrue(s['position'])
        self.assertIsNone(s['equity'])
        apply(s,rules(7000))
        self.assertEqual(apply(s,quote(8000)),'sold')

    def test_watchdog_and_rebound(self):
        s=held()
        apply(s,event('tick',12001))
        self.assertIsNone(s['equity'])
        self.assertEqual(apply(s,quote(15000,110)),'sold')
        self.assertGreater(s['tax'],0)
        self.assertEqual(s['tax'],(s['trades'][0]['sale']-s['trades'][0]['buy'])*D('.3'))

    def test_sleep(self):
        s=held()
        apply(s,event('pause',3000))
        apply(s,event('tick',DAY+1))
        apply(s,rules(DAY+2))
        apply(s,event('status',DAY+2,pair=PAIR,active=True,received=T+DAY+2))
        self.assertEqual(apply(s,quote(DAY+3000,110)),'sold')
        self.assertTrue(s['manual'])
        self.assertIsNone(s['opening'])
        self.assertIn('unknown midnight',s['gaps'])

    def test_retirement(self):
        s=held()
        apply(s,rules(2500,minimum=D(1)))
        apply(s,quote(3000,10))
        self.assertTrue(s['retired'])
        apply(s,quote(5000,110))
        with self.assertRaises(Refused):
            apply(s,event('resume',5000))

    def test_gap_example(self):
        s=ready()
        # Tight synthetic spread, tick and lot chosen to keep the planned ₹169.49.
        apply(s,rules(500,tick=D('.000001')))
        s['intent'].update(stop=D('.0472001'),costs=[[D(800),D('.01180002')]],limit=D('1.6949'))
        def tight(t,mid):
            return quote(t,bids=[[D(mid)-D('.000001'),D(10)]],
                         asks=[[D(mid)+D('.000001'),D(10)]])
        self.assertEqual(apply(s,tight(2000,100)),'bought')
        self.assertEqual(s['position']['qty'],D('1.6949'))
        apply(s,tight(3000,80))
        apply(s,tight(5000,80))
        self.assertAlmostEqual(float(s['trades'][0]['net']),-35.70,delta=.02)
        self.assertTrue(s['daily'])

    def test_duplicate_and_stale_status(self):
        s=ready()
        self.assertEqual(apply(s,entry()),'duplicate decision')
        apply(s,event('tick',1800001))
        self.assertIn('status unknown',apply(s,quote(1800002)))
