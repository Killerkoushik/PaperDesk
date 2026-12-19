"""No public transport or real clock changes in these exercises."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from campaign import offline_market as m
from desk.fixtures import encode,decode


class Markets(unittest.TestCase):
    def setUp(self):
        work=TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root=Path(work.name)/'archive'

    def test_replay(self):
        with patch('campaign.capture.HTTPSConnection',side_effect=AssertionError()):
            first=m.run(self.root,minutes=6,faults=True)
            second=m.run(self.root.parent/'other',minutes=6,faults=True)
        self.assertEqual(first,second)
        self.assertEqual(first['missed'],dict(zip(m.PAIRS,[2,1,1])))
        rows=list(m.read(self.root))
        self.assertTrue(any(r.get('probe') and r['success'] for r in rows))
        self.assertTrue(any(r['reason']=='open circuit' for r in rows))
        self.assertTrue(any(r['quality']=='DEGRADED' and r['kind']=='clock' for r in rows))
        self.assertTrue(any(r['reason']=='crossed' for r in rows))
        limited=next(r for r in rows if r['status']==429)
        self.assertGreaterEqual(limited['retry_at']-limited['received'],1000)
        with self.assertRaises(ValueError):
            m.verify(self.root,'invalid')
        file=next(self.root.rglob('*.gz'))
        file.chmod(0o600)
        file.write_bytes(file.read_bytes()[:-1])
        with self.assertRaisesRegex(ValueError,'changed segment'):
            list(m.read(self.root))

    def test_history(self):
        result=m.run(self.root,history_days=22)
        self.assertEqual(result['historical_hours'],dict.fromkeys(m.PAIRS,22*24))
        self.assertEqual(result['missed'],dict.fromkeys(m.PAIRS,0))
        self.assertFalse(any(m.daily(self.root).values()))
        self.assertFalse(any(m.daily(self.root,historical=True,cutoff=m.START).values()))
        for rows in m.daily(self.root,historical=True).values():
            self.assertEqual([r['event'] for r in rows],list(range(m.START-21*m.DAY,m.START+1,m.DAY)))

    def test_rule_change(self):
        def feed(j,now):
            status,raw,latency,h=m.fixture(j,now)
            if j.kind=='metadata' and j.slot>m.START:
                data=decode(raw)
                data[0]['min_notional']='20'
                raw=encode(data)
            return status,raw,latency,h
        result=m.run(self.root,17,transport=feed)
        self.assertTrue(result['rules_blocked'])
        self.assertEqual(result['missed'],dict.fromkeys(m.PAIRS,2))

    def test_candle_revision_and_retry(self):
        def feed(j,now):
            if j.kind=='hour' and j.retry==0:
                return 200,'[]',50,None
            status,raw,latency,h=m.fixture(j,now)
            if j.kind=='hour' and j.slot>m.START:
                data=decode(raw)
                data[-2]['volume']=12
                raw=encode(data)
            return status,raw,latency,h
        m.run(self.root,61,transport=feed)
        hours=[r for r in m.read(self.root) if r['kind']=='hour']
        self.assertEqual(sum(r['success'] for r in hours),6)
        self.assertEqual(sum(m.START in r.get('revisions',[]) for r in hours),3)
        self.assertTrue(all(r['lag_ms']>5000 for r in hours if r['success']))

    def test_budget(self):
        gate=m.Gate(2)
        gate.calls.extend([1,2])
        self.assertEqual(gate.ready('book',3),60001)
        gate.result('hour',3,429,90000)
        self.assertEqual(gate.ready('book',4),90003)
        self.assertEqual(m.retry_after('Thu, 01 Jan 1970 00:02:00 GMT',60000),60000)

    def test_clock_denial(self):
        def failed(t):
            raise OSError('clock inaccessible')
        result=m.run(self.root,1,clock=failed)
        self.assertEqual(result['missed'],dict.fromkeys(m.PAIRS,1))
        self.assertGreater(result['counts']['missing tracking report'],0)
