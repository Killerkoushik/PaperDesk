"""Calendar coverage and point-in-time candle selection."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from campaign.example import START, history, bands
from campaign.forward import freeze, Run
from campaign.rolling import Trailing
from campaign.rules import manifest
from desk.engine import DAY
from desk.fixtures import digest, encode
from desk.market import PAIRS, D


class ForwardTiming(unittest.TestCase):
    def test_exact_threshold_survives_new_day(self):
        costs=Trailing()
        with patch('campaign.rolling.SIZES',(50,)), patch('campaign.rolling.measure',lambda b,r,n:b['cost']):
            for p in PAIRS:
                for d in range(30):
                    for m in range(1368):
                        costs.add(dict(pair=p,received=d*DAY+m*60000,cost=D(m)),{})
            prior=costs.bands(30*DAY)
            self.assertIsNotNone(prior)
            for p in PAIRS:
                costs.add(dict(pair=p,received=30*DAY+60000,cost=D(9999)),{})
                self.assertEqual(costs.days[p][0],1368)
            self.assertEqual(costs.bands(30*DAY+60000),prior)
            costs.add(dict(pair=PAIRS[0],received=31*DAY,cost=D(1)),{})
            self.assertNotIn(0,costs.days[PAIRS[0]])

    def test_revision_at_decision(self):
        warm={p:rows[369:589] for p,rows in history().items()}
        p=PAIRS[0]
        def bar(price):
            return dict(event=START,open=D(100),high=D(105),low=D(95),close=D(price),volume=D(10))
        def step(seconds,price):
            t=START+seconds*1000
            inputs=[] if price is None else [dict(kind='candle',pair=p,received=t,bar=bar(price))]
            return dict(now=t,inputs=inputs)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'trial'
            # Exercise the delayed clock and SQLite replay in a temp-only run.
            with patch('campaign.validation.verify_record'), patch('campaign.forward.time.time_ns',return_value=0):
                freeze(path,manifest()[0],START,365,33,D(0),D(0),warm,bands()['base'],synthetic=False)
            run=Run(path)
            try:
                for t,value in [(0,None),(10,100),(40,101)]:
                    run.append(step(t,value))
                self.assertEqual(run.bars[p][-1],bar(101))
                result=run.append(step(60,None))
                run.append(step(80,102))
                expected=digest(encode(warm[p][-219:]+[bar(101)]))
                self.assertEqual(result['decision'][p]['candles_sha256'],expected)
                self.assertEqual(run.bars[p][-1],bar(101))
            finally:
                run.close()
            replay=Run(path)
            try:
                self.assertEqual(replay.bars[p][-1],bar(101))
                self.assertEqual(replay.head,run.head)
            finally:
                replay.close()
