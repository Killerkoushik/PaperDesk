import unittest
from unittest.mock import patch
from campaign import capture
from campaign.feasibility import calculate
from desk.fixtures import book, rules, PAIR, T
from desk.engine import DAY
from desk.market import check_book, Refused


class Timing(unittest.TestCase):
    def test_absolute_deadlines(self):
        for interval in (1000,5000,60000):
            for phase in range(60):
                now=T+phase*1000+37
                due=capture.next_book(now,interval,5000)
                self.assertTrue(now<due<=now+interval)
                self.assertEqual((due+5000)%interval,0)
                final=due+(T+60000-5000-due)//interval*interval
                self.assertEqual(final,T+55000)
        for args in ((7000,5000),(60000,0),(60000,10000)):
            with self.assertRaises(ValueError):
                capture.next_book(T,*args)

    def test_full_day_jitter(self):
        def stream():
            yield PAIR,rules(-60000)
            for i in range(1440):
                at=T+i*60000
                due=capture.next_book(at-59000,60000,5000)
                yield PAIR,book(due-T+i%3100,event=due-100,uncertainty=250,id=i)
        with patch.object(capture,'records',return_value=stream()):
            samples=list(capture.measured(None,None,T))
        self.assertEqual(len(samples),1440)
        for i,(b,r) in enumerate(samples):
            self.assertEqual(b['now'],T+i*60000)
            check_book(b,b['now'],None,r)

    def test_late_and_duplicate_book(self):
        events=[rules(-60000),book(-2000,id=1),book(-500,id=2),book(1,id=3)]
        with patch.object(capture,'records',return_value=((PAIR,e) for e in events)):
            (b,r),(late,_)=capture.measured(None,None,T)
        self.assertEqual(b['id'],2)
        with self.assertRaises(Refused):
            check_book(late,late['now'],None,r)

    def test_status_at_cutoff(self):
        for age,status,active,count in [(DAY-1,1800000,True,1),(DAY,1,True,0),
                (2000000,1800001,True,0),(2000000,100,False,0),(2000000,-1,True,0)]:
            events=[rules(-age),book(-200,id=1),
                    dict(kind='status',received=T-status,active=active,pair=PAIR)]
            with patch.object(capture,'records',return_value=((PAIR,e) for e in sorted(events,key=lambda e:e['received']))):
                report=calculate(capture.measured(None,None,T),T,{})
            self.assertEqual(report['coverage'][PAIR][0],count,(age,status,active))

    def test_rule_change_before_cutoff(self):
        from desk.market import D
        events=[rules(-10000),book(-300,id=1),rules(-100,tick=D('100000'))]
        with patch.object(capture,'records',return_value=((PAIR,e) for e in events)):
            report=calculate(capture.measured(None,None,T),T,{})
        self.assertEqual(report['coverage'][PAIR][0],0)
