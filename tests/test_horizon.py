"""A synthetic year with no breakout. Missing power and cycles must stay R1."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from desk.engine import DAY
from desk.fixtures import rules,book
from desk.market import PAIRS,D
from campaign.rules import manifest
from campaign.forward import freeze,Run
from campaign.example import bands,START
from campaign.validation import verify_record


class Horizon(unittest.TestCase):
    def test_flat_year(self):
        def bar(t):
            return dict(event=t,open=D(100),low=D(99),high=D(101),close=D(100),volume=D(1))
        history={p:[bar(START-i*DAY) for i in reversed(range(220))] for p in PAIRS}
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'year'
            freeze(path,manifest()[0],START,365,33,D(10),D('.20'),history,bands()['base'])
            service=Run(path)
            try:
                for day in range(366):
                    t=START+day*DAY
                    if day==365:
                        service.process(dict(now=t-32000))
                    else:
                        self.assertIsNone(service.reports)
                    events=[]
                    for p in PAIRS:
                        events.extend([rules(pair=p,effective=t,received=t),
                            dict(kind='status',pair=p,active=True,received=t),
                            dict(kind='candle',pair=p,bar=bar(t),received=t),
                            book(pair=p,event=t,received=t,id=day)])
                    service.process(dict(now=t,inputs=events))
                self.assertFalse(service.failures)
                report=service.reports['primary']
                self.assertEqual(report['level'],'R1')
                self.assertEqual(report['trades'],0)
                self.assertEqual(report['rupees'],-83)
                self.assertEqual(report['available_cash'],2000)
                self.assertFalse(report['statistical'])
            finally:
                service.close()

    def test_unapproved_version(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'record'
            with patch('campaign.validation.roles',return_value=dict(record=str(path),validator=12)), \
                 patch('campaign.validation.trusted',return_value=dict(commitment='forged')):
                with self.assertRaises(PermissionError):
                    verify_record(path,manifest()[0],START,365,{},bands(),33,D(0),D(0))
